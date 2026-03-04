"""Base Tool Interface — with OpenAI-compatible function calling schema"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from enum import Enum


class ToolResultStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    PENDING = "pending"


class ToolResult(BaseModel):
    status: ToolResultStatus
    data: Optional[Any] = None
    error: Optional[str] = None


class BaseTool(ABC):
    name: str = ""
    description: str = ""

    # Subclasses override this to declare their parameter schema
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {},
        "required": []
    }

    def __init__(self):
        if not self.name:
            raise ValueError(f"Tool {self.__class__.__name__} must have a name")

    @property
    def schema(self) -> Dict[str, Any]:
        """Return OpenAI-compatible function calling schema"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }

    def to_openai_tool(self) -> Dict[str, Any]:
        return self.schema

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        pass
