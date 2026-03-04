"""Agent Orchestrator — Enterprise Brain with native function calling, retry, cache, events"""
import logging
import json
import uuid
import time
from typing import Dict, Any, Optional, List
from app.core.router import AgentRouter
from app.core.agent_loader import AgentLoader
from app.llm.openrouter_provider import OpenRouterProvider
from app.memory.supabase_memory import SupabaseMemory
from app.memory.vector_memory import vector_memory
from app.core.tool_registry import tool_registry
from app.core.event_bus import event_bus
from app.core.sub_agent import SubAgentRunner
from app.core.execution_log import ExecutionLogger

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """Central orchestrator — native tool calling, retry, caching, full observability"""

    def __init__(self):
        self.router = AgentRouter()
        self.agent_loader = AgentLoader()
        self.memory = SupabaseMemory()
        self.llm = OpenRouterProvider()
        self.execution_logger = ExecutionLogger()
        self.tools = tool_registry.tools
        self.sub_agent_runner = SubAgentRunner(
            llm=self.llm,
            agent_loader=self.agent_loader,
            memory=self.memory,
            event_bus=event_bus
        )
        logger.info("[INIT] AgentOrchestrator ready (enterprise mode)")

    # ─── Main pipeline ─────────────────────────────────────────────
    async def process(
        self,
        message: str,
        user_id: str,
        tenant_id: Optional[str] = None,
        session_id: Optional[str] = None,
        channel: str = "web",
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        run_id = str(uuid.uuid4())
        start_time = time.time()

        await event_bus.emit("run_started", {
            "run_id": run_id, "user_id": user_id, "message": message[:120], "channel": channel
        })

        try:
            # 1. Route
            available_agents = self.agent_loader.list_agents()
            agent_name = await self.router.select_agent_llm(self.llm, message, available_agents)
            agent_config = self.agent_loader.load_agent(agent_name)
            if not agent_config:
                agent_name = self.router.select_agent(message, channel)
                agent_config = self.agent_loader.load_agent(agent_name) or {}

            await event_bus.emit("agent_selected", {"run_id": run_id, "agent": agent_name})

            # 2. Memory (Short-term & Long-term RAG)
            history = self.memory.get_history(
                user_id, tenant_id=tenant_id, session_id=session_id,
                limit=agent_config.get("memory_limit", 10)
            )
            rag_knowledge = vector_memory.search_similar(message, user_id=user_id, tenant_id=tenant_id)

            # 3. Build tool schemas for allowed tools
            allowed_tool_names = agent_config.get("allowed_tools", [])
            tool_schemas = [
                self.tools[t].schema
                for t in allowed_tool_names
                if t in self.tools
            ]

            # 4. Build prompt
            prompt = self._build_prompt(agent_config, message, history, rag_context="\n".join(rag_knowledge) if rag_knowledge else "")

            # 5. Call LLM (with native tool schemas if any)
            await event_bus.emit("llm_started", {"run_id": run_id, "agent": agent_name})
            llm_response = await self.llm.generate(
                prompt=prompt,
                system_prompt=agent_config.get("system_prompt"),
                temperature=agent_config.get("temperature", 0.7),
                tools=tool_schemas if tool_schemas else None
            )
            await event_bus.emit("llm_done", {
                "run_id": run_id,
                "model": llm_response.model,
                "tokens": len(llm_response.content.split()),
                "tool_calls_requested": len(llm_response.tool_calls or [])
            })

            # 6. Execute tool calls (from native function calling first, fallback to regex)
            tool_calls_to_run = llm_response.tool_calls or []

            # Fallback: if no native tool calls but response has JSON tool pattern (old models)
            if not tool_calls_to_run and llm_response.content:
                tool_calls_to_run = self._extract_tool_calls_regex(llm_response.content)

            tool_results = []
            for tool_call in tool_calls_to_run:
                tool_name = tool_call.get("tool")
                if tool_name in allowed_tool_names:
                    await event_bus.emit("tool_called", {
                        "run_id": run_id, "tool": tool_name, "params": tool_call.get("params", {})
                    })
                    result = await self._execute_tool(tool_call)
                    tool_results.append(result)
                    await event_bus.emit("tool_result", {
                        "run_id": run_id, "tool": tool_name, "success": result.get("success")
                    })

            # 7. Sub-agents
            sub_agent_results = []
            sub_agents = agent_config.get("sub_agents", [])
            if sub_agents:
                sub_agent_results = await self.sub_agent_runner.run_parallel(
                    sub_agent_names=sub_agents,
                    task=message,
                    parent_run_id=run_id,
                    user_id=user_id
                )

            # 8. If tools ran, do a second LLM pass to synthesize final response
            final_response = llm_response.content
            if tool_results:
                tool_summary = "\n".join(
                    f"- {r['tool']}: {json.dumps(r.get('result', r.get('error')))}"
                    for r in tool_results
                )
                synthesis_prompt = (
                    f"User asked: {message}\n\n"
                    f"Tool results:\n{tool_summary}\n\n"
                    f"Using the above results, write a clear, helpful response to the user."
                )
                synthesis = await self.llm.generate(
                    prompt=synthesis_prompt,
                    system_prompt=agent_config.get("system_prompt"),
                    temperature=0.4
                )
                final_response = synthesis.content

            # 9. Save memory (SQLite + Vector)
            self.memory.save_message(user_id, "user", message, tenant_id=tenant_id, session_id=session_id)
            self.memory.save_message(user_id, "assistant", final_response, tenant_id=tenant_id, session_id=session_id)
            vector_memory.save_memory(user_id, message, "user", tenant_id=tenant_id)
            vector_memory.save_memory(user_id, final_response, "assistant", tenant_id=tenant_id)

            duration_ms = int((time.time() - start_time) * 1000)
            result_data = {
                "success": True,
                "run_id": run_id,
                "agent": agent_name,
                "response": final_response,
                "tool_calls": tool_results or None,
                "sub_agents": sub_agent_results or None,
                "metadata": {
                    "provider": llm_response.provider,
                    "model": llm_response.model,
                    "duration_ms": duration_ms
                }
            }

            self.execution_logger.save(run_id, {
                "user_id": user_id, "tenant_id": tenant_id,
                "agent": agent_name, "message": message,
                "response": final_response,
                "tool_calls": tool_results,
                "sub_agents": sub_agent_results,
                "success": True, "model": llm_response.model, "duration_ms": duration_ms
            })

            await event_bus.emit("run_done", {"run_id": run_id, "success": True, "duration_ms": duration_ms})
            return result_data

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Orchestration error: {e}", exc_info=True)
            await event_bus.emit("run_error", {"run_id": run_id, "error": str(e)})
            self.execution_logger.save(run_id, {
                "user_id": user_id, "tenant_id": tenant_id,
                "message": message, "success": False,
                "error": str(e), "duration_ms": duration_ms
            })
            return {"success": False, "run_id": run_id, "error": str(e)}

    # ─── Helpers ───────────────────────────────────────────────────
    def _build_prompt(self, agent_config: Dict, message: str, history: List[Dict], rag_context: str = "") -> str:
        parts = []
        if agent_config.get("system_prompt"):
            parts.append(f"System: {agent_config['system_prompt']}")
        if rag_context:
            parts.append(f"Relevant past knowledge/context:\n{rag_context}")
        if history:
            parts.append("Conversation history:")
            for msg in history[-6:]:
                parts.append(f"{msg['role'].capitalize()}: {msg['content']}")
        parts.append(f"User: {message}")
        parts.append("Assistant:")
        return "\n\n".join(parts)

    def _extract_tool_calls_regex(self, content: str) -> List[Dict]:
        """Fallback regex parser for models that don't support function calling"""
        import re
        tool_calls = []
        try:
            matches = re.findall(r'\{[^{}]*"tool"[^{}]*\}', content)
            for match in matches:
                try:
                    data = json.loads(match)
                    if "tool" in data:
                        tool_calls.append({"tool": data["tool"], "params": data.get("params", {})})
                except Exception:
                    pass
        except Exception:
            pass
        return tool_calls

    async def _execute_tool(self, tool_call: Dict) -> Dict:
        tool_name = tool_call.get("tool")
        params = tool_call.get("params", {})
        tool = self.tools.get(tool_name)
        if not tool:
            return {"tool": tool_name, "error": "Tool not found", "success": False}
        try:
            result = await tool.execute(**params)
            return {"tool": tool_name, "result": result.model_dump(), "success": result.status == "success"}
        except Exception as e:
            logger.error(f"Tool error ({tool_name}): {e}")
            return {"tool": tool_name, "error": str(e), "success": False}