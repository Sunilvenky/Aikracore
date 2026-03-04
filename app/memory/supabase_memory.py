"""Supabase Memory Module for persistent conversation storage"""
import logging
from typing import List, Dict, Optional
from datetime import datetime

from supabase import create_client, Client
from app.config import settings

logger = logging.getLogger(__name__)

class SupabaseMemory:
    """Supabase-based conversation memory"""
    
    def __init__(self):
        if not settings.supabase_url or not settings.supabase_key:
            logger.warning("Supabase URL or Key not set. Memory may fail.")
            self.client = None
            return
            
        self.client: Client = create_client(settings.supabase_url, settings.supabase_key)
        logger.info("Supabase PostgreSQL memory initialized")

    def get_history(self, user_id: str, tenant_id: Optional[str] = None, session_id: Optional[str] = None, limit: int = 20) -> List[Dict]:
        """Get conversation history from Supabase"""
        if not self.client:
            return []
            
        try:
            query = self.client.table("memory").select("*").eq("user_id", user_id)
            if tenant_id:
                query = query.eq("tenant_id", tenant_id)
            if session_id:
                query = query.eq("session_id", session_id)
                
            response = query.order("created_at", desc=True).limit(limit).execute()
            
            messages = response.data
            result = []
            for msg in reversed(messages):
                data = {
                    "role": msg.get("role"),
                    "content": msg.get("content"),
                    "timestamp": msg.get("created_at")
                }
                result.append(data)
            return result
        except Exception as e:
            logger.error(f"Error getting Supabase history: {e}")
            return []
            
    def save_message(self, user_id: str, role: str, content: str, tenant_id: Optional[str] = None, session_id: Optional[str] = None):
        """Save a message to Supabase"""
        if not self.client:
            return
            
        try:
            payload = {
                "user_id": user_id,
                "role": role,
                "content": content,
                "tenant_id": tenant_id,
                "session_id": session_id
            }
            self.client.table("memory").insert(payload).execute()
        except Exception as e:
            logger.error(f"Error saving message to Supabase: {e}")
