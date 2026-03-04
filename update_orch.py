import os

# The clean code for your orchestrator
orchestrator_logic = """
\"\"\"Agent Orchestrator - The Heart of AikraCore\"\"\"
import logging
import json
import re
from typing import Dict, Any, Optional, List
from app.core.router import AgentRouter
from app.core.agent_loader import AgentLoader
from app.llm.openrouter_provider import OpenRouterProvider
from app.memory.sqlite_memory import SQLiteMemory
from app.tools.whatsapp_tool import WhatsAppTool
from app.tools.booking_tool import BookingTool

logger = logging.getLogger(__name__)

class AgentOrchestrator:
    def __init__(self):
        self.router = AgentRouter()
        self.agent_loader = AgentLoader()
        self.memory = SQLiteMemory()
        self.llm = OpenRouterProvider()
        self.tools = {
            "whatsapp": WhatsAppTool(),
            "booking": BookingTool()
        }
        logger.info("AgentOrchestrator initialized")

    async def process(self, message: str, user_id: str, channel: str = "whatsapp") -> Dict[str, Any]:
        try:
            # 1. Route to specific agent
            agent_name = self.router.select_agent(message, channel)
            agent_config = self.agent_loader.load_agent(agent_name)
            
            # 2. Fetch context from SQLite
            history = self.memory.get_history(user_id, limit=agent_config.get("memory_limit", 10))
            
            # 3. Build the prompt and generate response
            prompt = self._build_prompt(agent_config, message, history)
            llm_res = await self.llm.generate(
                prompt=prompt, 
                system_prompt=agent_config.get("system_prompt"),
                temperature=agent_config.get("temperature", 0.7)
            )
            
            # 4. Handle tool execution (JSON extraction)
            tool_calls = self._extract_tool_calls(llm_res.content)
            tool_results = []
            for call in tool_calls:
                if call.get("tool") in agent_config.get("allowed_tools", []):
                    res = await self._execute_tool(call)
                    tool_results.append(res)

            # 5. Commit to memory
            self.memory.save_message(user_id, "user", message)
            self.memory.save_message(user_id, "assistant", llm_res.content)

            return {
                "success": True,
                "response": llm_res.content,
                "tools": tool_results,
                "agent": agent_name
            }
        except Exception as e:
            logger.error(f"Orchestration error: {e}", exc_info=True)
            return {"success": False, "error": str(e)}

    def _build_prompt(self, config, message, history):
        parts = []
        if history:
            parts.append("### Conversation History")
            for m in history:
                parts.append(f"{m['role'].capitalize()}: {m['content']}")
        parts.append(f"User: {message}")
        return "\\n\\n".join(parts)

    def _extract_tool_calls(self, content: str) -> List[Dict]:
        try:
            # Simple regex to find JSON blocks containing "tool"
            return [json.loads(m) for m in re.findall(r'\\{.*?\"tool\".*?\\}', content)]
        except:
            return []

    async def _execute_tool(self, tool_call: Dict) -> Dict:
        name = tool_call.get("tool")
        tool = self.tools.get(name)
        if not tool: return {"error": "Tool not found"}
        return await tool.execute(**tool_call.get("params", {}))
"""

with open('app/core/orchestrator.py', 'w') as f:
    f.write(orchestrator_logic.strip())

print("Successfully updated app/core/orchestrator.py with clean code!")