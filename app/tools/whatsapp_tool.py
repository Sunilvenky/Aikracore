"""WhatsApp Tool — with OpenAI function calling schema"""
import logging
import httpx
from typing import Dict, Any, Optional
from app.tools.base import BaseTool, ToolResult, ToolResultStatus
from app.config import settings

logger = logging.getLogger(__name__)


class WhatsAppTool(BaseTool):
    name = "whatsapp"
    description = "Send WhatsApp messages and check API health via the deployed WhatsApp gateway"

    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["send_message", "health_check"],
                "description": "The WhatsApp action to perform"
            },
            "phone_number": {
                "type": "string",
                "description": "Recipient phone number in international format e.g. +919876543210"
            },
            "message": {
                "type": "string",
                "description": "Text message content to send"
            }
        },
        "required": ["action"]
    }

    def __init__(self):
        super().__init__()
        self.base_url = settings.whatsapp_api_base_url
        self.api_key = settings.whatsapp_api_key
        logger.info(f"WhatsAppTool initialized with API: {self.base_url}")

    async def execute(self, **kwargs) -> ToolResult:
        action = kwargs.get("action")
        try:
            if action == "send_message":
                return await self._send_message(kwargs.get("phone_number"), kwargs.get("message"))
            elif action == "health_check":
                return await self._health_check()
            else:
                return ToolResult(status=ToolResultStatus.ERROR, error=f"Unknown action: {action}")
        except Exception as e:
            logger.error(f"WhatsApp tool error: {e}")
            return ToolResult(status=ToolResultStatus.ERROR, error=str(e))

    async def _send_message(self, phone_number: str, message: str) -> ToolResult:
        endpoint = f"{self.base_url}/api/send-message"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {"phone": phone_number, "message": message}
        async with httpx.AsyncClient() as client:
            response = await client.post(endpoint, headers=headers, json=payload, timeout=30.0)
            response.raise_for_status()
            data = response.json()
            return ToolResult(status=ToolResultStatus.SUCCESS, data={"message_id": data.get("messageId"), "status": "sent"})

    async def _health_check(self) -> ToolResult:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/health", timeout=10.0)
                return ToolResult(status=ToolResultStatus.SUCCESS, data={"status": "connected", "api_url": self.base_url})
        except Exception as e:
            return ToolResult(status=ToolResultStatus.ERROR, error=str(e))