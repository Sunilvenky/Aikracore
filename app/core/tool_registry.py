"""Dynamic Tool Registry for managing and discovering tools"""
import inspect
import importlib
import pkgutil
import logging
from typing import Dict, Type

import app.tools
from app.tools.base import BaseTool

logger = logging.getLogger(__name__)

class ToolRegistry:
    """Discovers and manages available tools"""
    def __init__(self):
        self.tools: Dict[str, BaseTool] = {}
        self._discover_tools()

    def _discover_tools(self):
        """Auto-discover tools in the app.tools package"""
        for _, module_name, is_pkg in pkgutil.iter_modules(app.tools.__path__, app.tools.__name__ + "."):
            try:
                module = importlib.import_module(module_name)
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if issubclass(obj, BaseTool) and obj != BaseTool:
                        tool_instance = obj()
                        self.tools[tool_instance.name] = tool_instance
                        logger.info(f"Registered tool: {tool_instance.name}")
            except Exception as e:
                logger.error(f"Failed to load tool from module {module_name}: {e}")

    def get_tool(self, name: str) -> BaseTool:
        return self.tools.get(name)

    def list_tools(self) -> list:
        return list(self.tools.values())

tool_registry = ToolRegistry()
