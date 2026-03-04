"""Booking Tool — with OpenAI function calling schema"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from app.tools.base import BaseTool, ToolResult, ToolResultStatus
from app.config import settings

logger = logging.getLogger(__name__)


class BookingTool(BaseTool):
    name = "booking"
    description = "Check travel availability and create bookings for hotels, flights, and tours"

    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["check_availability", "create_booking"],
                "description": "The booking action to perform"
            },
            "destination": {
                "type": "string",
                "description": "Travel destination or hotel location"
            },
            "check_in": {
                "type": "string",
                "description": "Check-in date in YYYY-MM-DD format"
            },
            "check_out": {
                "type": "string",
                "description": "Check-out date in YYYY-MM-DD format"
            },
            "guests": {
                "type": "integer",
                "description": "Number of guests",
                "default": 1
            },
            "booking_id": {
                "type": "string",
                "description": "Booking ID to confirm or retrieve"
            }
        },
        "required": ["action"]
    }

    def __init__(self):
        super().__init__()
        self.api_url = settings.booking_api_url
        self.api_key = settings.booking_api_key
        logger.info("BookingTool initialized")

    async def execute(self, **kwargs) -> ToolResult:
        action = kwargs.get("action")
        try:
            if action == "check_availability":
                return await self._check_availability(kwargs)
            elif action == "create_booking":
                return await self._create_booking(kwargs)
            else:
                return ToolResult(status=ToolResultStatus.ERROR, error=f"Unknown action: {action}")
        except Exception as e:
            logger.error(f"Booking tool error: {e}")
            return ToolResult(status=ToolResultStatus.ERROR, error=str(e))

    async def _check_availability(self, params: Dict) -> ToolResult:
        mock_data = {
            "available": True,
            "destination": params.get("destination", "Any"),
            "check_in": params.get("check_in"),
            "check_out": params.get("check_out"),
            "options": [
                {"id": "hotel_001", "name": "Grand Hotel", "price_per_night": 150, "currency": "USD", "available_rooms": 3},
                {"id": "hotel_002", "name": "City Suites", "price_per_night": 95, "currency": "USD", "available_rooms": 7},
            ]
        }
        return ToolResult(status=ToolResultStatus.SUCCESS, data=mock_data)

    async def _create_booking(self, params: Dict) -> ToolResult:
        booking_id = f"BK{datetime.now().strftime('%Y%m%d%H%M%S')}"
        return ToolResult(
            status=ToolResultStatus.SUCCESS,
            data={"booking_id": booking_id, "status": "confirmed", "details": params}
        )