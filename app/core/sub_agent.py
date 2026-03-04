"""Sub-Agent Runner - Enables agents to spawn child agents for parallel task decomposition"""
import logging
import asyncio
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class SubAgentRunner:
    """Runs child agents in parallel and merges their results"""

    def __init__(self, llm, agent_loader, memory, event_bus):
        self.llm = llm
        self.agent_loader = agent_loader
        self.memory = memory
        self.event_bus = event_bus

    async def run(self, agent_name: str, task: str, parent_run_id: str, user_id: str) -> Dict[str, Any]:
        """Run a single sub-agent for a given task"""
        agent_config = self.agent_loader.load_agent(agent_name)
        if not agent_config:
            return {"agent": agent_name, "success": False, "error": "Agent not found"}

        await self.event_bus.emit("sub_agent_started", {
            "agent": agent_name,
            "task": task[:120],
            "parent_run_id": parent_run_id
        })

        try:
            system_prompt = agent_config.get("system_prompt", "You are a helpful assistant.")
            prompt = f"{system_prompt}\n\nTask: {task}\nResponse:"

            llm_response = await self.llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=agent_config.get("temperature", 0.5)
            )

            await self.event_bus.emit("sub_agent_done", {
                "agent": agent_name,
                "parent_run_id": parent_run_id,
                "success": True,
                "tokens": len(llm_response.content.split())
            })

            return {"agent": agent_name, "success": True, "result": llm_response.content}

        except Exception as e:
            logger.error(f"SubAgent {agent_name} error: {e}")
            await self.event_bus.emit("sub_agent_done", {
                "agent": agent_name, "parent_run_id": parent_run_id, "success": False, "error": str(e)
            })
            return {"agent": agent_name, "success": False, "error": str(e)}

    async def run_parallel(self, sub_agent_names: List[str], task: str, parent_run_id: str, user_id: str) -> List[Dict[str, Any]]:
        """Run multiple sub-agents in parallel"""
        tasks = [self.run(name, task, parent_run_id, user_id) for name in sub_agent_names]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return list(results)
