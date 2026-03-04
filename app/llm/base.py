"""Base LLM Interface"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from pydantic import BaseModel


class LLMResponse(BaseModel):
    content: str
    provider: str
    model: str
    usage: Optional[Dict[str, int]] = None
    raw_response: Optional[Any] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None  # Parsed from function calling API


class BaseLLM(ABC):
    def __init__(self, provider_name: str):
        self.provider_name = provider_name

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7, max_tokens: Optional[int] = None, tools: Optional[List[Dict]] = None) -> LLMResponse:
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        pass
