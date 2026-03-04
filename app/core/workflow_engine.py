"""Workflow DAG Engine for complex orchestrations"""
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

class WorkflowEngine:
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    async def execute_workflow(self, workflow_def: Dict[str, Any], initial_input: str, user_id: str, tenant_id: str, session_id: str):
        """
        Executes a workflow state machine.
        workflow_def example:
        {
            "start": "agent_a",
            "nodes": {
                "agent_a": { "type": "agent", "name": "support", "next": "eval_result" },
                "eval_result": { "type": "condition", "target": "is_resolved", "if_true": "end", "if_false": "agent_b" },
                "agent_b": { "type": "agent", "name": "escalation", "next": "end" }
            }
        }
        """
        current_node_id = workflow_def.get("start")
        context = {
            "input": initial_input,
            "last_result": None,
            "history": []
        }
        max_steps = 20
        steps = 0
        
        while current_node_id and current_node_id != "end" and steps < max_steps:
            steps += 1
            node = workflow_def["nodes"].get(current_node_id)
            if not node:
                logger.error(f"Node {current_node_id} not found in workflow")
                break
                
            logger.info(f"Workflow at node: {current_node_id} ({node['type']})")
            
            if node["type"] == "agent":
                agent_name = node["name"]
                
                # We use the main orchestrator to process but bypassing router
                agent_config = self.orchestrator.agent_loader.get_agent(agent_name)
                if not agent_config:
                    break
                    
                message = context["last_result"]["response"] if context["last_result"] else context["input"]
                
                # Mock call or real sub-process call
                result = await self.orchestrator.process(
                    message=message,
                    user_id=user_id,
                    tenant_id=tenant_id,
                    session_id=session_id,
                    channel="workflow",
                    # By passing the orchestrator itself, we can simulate an agent run
                )
                
                context["last_result"] = result
                context["history"].append({"node": current_node_id, "result": result})
                current_node_id = node.get("next", "end")
                
            elif node["type"] == "condition":
                # Very basic string match for now
                last_text = context["last_result"]["response"].lower() if context["last_result"] else ""
                condition = node.get("target", "").lower()
                
                if condition in last_text:
                    current_node_id = node.get("if_true", "end")
                else:
                    current_node_id = node.get("if_false", "end")
            else:
                break
                
        return context
