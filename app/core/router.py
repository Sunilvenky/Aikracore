"""Agent Router - Decides which agent handles each request"""
import logging
import re
from typing import Dict,List

logger=logging.getLogger(__name__)

class AgentRouter:
    """Routes requests to appropriate agents"""
    
    def __init__(self):
        self.routes={
            "booking":["book","reservation","hotel","flight","trip","travel","stay","room","check availability"],
            "support":["help","support","issue","problem","question","assist","contact","complaint"],
            "info":["hours","location","price","cost","when","where","what","how much"]
        }
        self.defaults={"whatsapp":"booking","api":"support"}
        logger.info("AgentRouter initialized")
    
    def select_agent(self,message:str,channel:str="whatsapp")->str:
        """Select best agent for message via keywords (sync)"""
        message_lower=message.lower()
        
        # Check explicit mention
        match=re.search(r'@(booking|support|info)',message_lower)
        if match:
            return match.group(1)
        
        # Keyword matching
        scores={}
        for agent,keywords in self.routes.items():
            score=sum(1 for kw in keywords if kw in message_lower)
            if score>0:
                scores[agent]=score
        
        if scores:
            selected=max(scores,key=lambda x: scores[x])
            logger.info(f"Routed to {selected} (score: {scores[selected]})")
            return selected
        
        # Default
        default=self.defaults.get(channel,"support")
        logger.info(f"Default keyword routing to {default}")
        return default

    async def select_agent_llm(self,llm_provider,message:str,agent_list:List[str])->str:
        """Advanced routing using LLM"""
        prompt=f"Based on the message: '{message}', which agent should handle this? \nAvailable agents: {', '.join(agent_list)}\nReturn ONLY the agent name."
        try:
            res=await llm_provider.generate(prompt=prompt,system_prompt="You are a smart router. Reply ONLY with the agent name.",temperature=0.0)
            target=res.content.strip().lower()
            if target in agent_list:
                logger.info(f"LLM Routed to {target}")
                return target
        except Exception as e:
            logger.error(f"LLM Routing error: {e}")
        
        return self.select_agent(message) # Fallback to keyword