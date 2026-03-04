"""Agent Loader - Configuration-driven agent management with full CRUD"""
import json
import os
import logging
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)


class AgentLoader:
    """Loads, caches, creates, updates and deletes agent configs from JSON files"""

    def __init__(self, agents_dir: str = "agents"):
        self.agents_dir = agents_dir
        self._cache: Dict[str, Dict] = {}
        os.makedirs(self.agents_dir, exist_ok=True)
        logger.info(f"AgentLoader dir: {os.path.abspath(self.agents_dir)}")
        self._load_agents()

    def _load_agents(self):
        files = [f for f in os.listdir(self.agents_dir) if f.endswith(".json")]
        if not files:
            self._create_default_agents()
            files = [f for f in os.listdir(self.agents_dir) if f.endswith(".json")]
        for filename in files:
            self._load_file(filename)

    def _load_file(self, filename: str):
        filepath = os.path.join(self.agents_dir, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                config = json.load(f)
                name = config.get("name", filename.replace(".json", ""))
                self._cache[name] = config
                logger.info(f"Loaded agent: {name}")
        except Exception as e:
            logger.error(f"Failed to load {filename}: {e}")

    def _create_default_agents(self):
        defaults = [
            {
                "name": "booking",
                "display_name": "Booking Assistant",
                "system_prompt": "You are a travel booking assistant. Help users book hotels, flights, and tours. Use the booking tool to check availability and create reservations.",
                "allowed_tools": ["booking", "whatsapp"],
                "temperature": 0.4,
                "memory_limit": 10,
                "sub_agents": [],
                "channels": ["whatsapp", "web"],
                "enabled": True,
                "description": "Handles travel and accommodation bookings"
            },
            {
                "name": "support",
                "display_name": "Customer Support",
                "system_prompt": "You are a customer support agent. Help users with their issues, questions, and complaints. Be empathetic and professional.",
                "allowed_tools": ["whatsapp"],
                "temperature": 0.7,
                "memory_limit": 20,
                "sub_agents": [],
                "channels": ["whatsapp", "web"],
                "enabled": True,
                "description": "Handles customer queries and complaints"
            },
            {
                "name": "researcher",
                "display_name": "Research Agent",
                "system_prompt": "You are a highly capable research agent. Analyze information deeply, synthesize insights, and present findings clearly and concisely.",
                "allowed_tools": [],
                "temperature": 0.3,
                "memory_limit": 5,
                "sub_agents": [],
                "channels": ["web"],
                "enabled": True,
                "description": "Performs deep analysis and research tasks"
            }
        ]
        for agent in defaults:
            self.save_agent(agent["name"], agent)

    # ─── Read ───────────────────────────────────────────────

    def load_agent(self, name: str) -> Optional[Dict]:
        return self._cache.get(name)

    def list_agents(self) -> List[str]:
        return [n for n, c in self._cache.items() if c.get("enabled", True)]

    def list_agents_full(self) -> List[Dict]:
        """Return full config for all agents"""
        return list(self._cache.values())

    def get_agent(self, name: str) -> Optional[Dict]:
        return self._cache.get(name)

    # ─── Write ──────────────────────────────────────────────

    def save_agent(self, name: str, config: Dict) -> bool:
        """Create or update an agent config (persists to disk)"""
        config["name"] = name
        filepath = os.path.join(self.agents_dir, f"{name}.json")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            self._cache[name] = config
            logger.info(f"Saved agent: {name}")
            return True
        except Exception as e:
            logger.error(f"Failed to save agent {name}: {e}")
            return False

    def delete_agent(self, name: str) -> bool:
        """Delete an agent config from disk and cache"""
        filepath = os.path.join(self.agents_dir, f"{name}.json")
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
            self._cache.pop(name, None)
            logger.info(f"Deleted agent: {name}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete agent {name}: {e}")
            return False

    def reload(self):
        """Hot-reload all agents from disk"""
        self._cache.clear()
        self._load_agents()