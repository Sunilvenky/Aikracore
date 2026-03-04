import os

# Create directories if they don't exist
os.makedirs("app/core", exist_ok=True)
os.makedirs("app/memory", exist_ok=True)
os.makedirs("app/tools", exist_ok=True)

# 1. Create SQLite Memory logic
memory_code = """
import sqlite3
import json
import logging
import os
from typing import List, Dict

class SQLiteMemory:
    def __init__(self, db_path='logs/aikracore.db'):
        os.makedirs('logs', exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._setup_db()

    def _setup_db(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS messages 
             (user_id TEXT, role TEXT, content TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
        self.conn.commit()

    def save_message(self, user_id, role, content):
        self.cursor.execute('INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)', (user_id, role, content))
        self.conn.commit()

    def get_history(self, user_id, limit=10) -> List[Dict]:
        self.cursor.execute('SELECT role, content FROM messages WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?', (user_id, limit))
        rows = self.cursor.fetchall()
        return [{'role': r, 'content': c} for r, c in reversed(rows)]
"""

# 2. Basic Tool logic
tool_code = """
class BaseTool:
    async def execute(self, **kwargs):
        return "Tool result"

class WhatsAppTool(BaseTool):
    async def execute(self, to: str, message: str):
        return f"Message sent to {to}"

class BookingTool(BaseTool):
    async def execute(self, destination: str):
        return f"Searching flights to {destination}"
"""

# 3. Router and Loader logic
router_code = """
class AgentRouter:
    def select_agent(self, message: str, channel: str):
        return "general_agent"

class AgentLoader:
    def load_agent(self, name: str):
        return {
            "name": name,
            "system_prompt": "You are AikraCore, a helpful AI assistant.",
            "allowed_tools": ["whatsapp", "booking"],
            "memory_limit": 10
        }
"""

with open('app/memory/sqlite_memory.py', 'w') as f: f.write(memory_code.strip())
with open('app/tools/whatsapp_tool.py', 'w') as f: f.write(tool_code.strip())
with open('app/tools/booking_tool.py', 'w') as f: f.write(tool_code.strip())
with open('app/core/router.py', 'w') as f: f.write(router_code.strip())
with open('app/core/agent_loader.py', 'w') as f: f.write(router_code.strip())

print("Successfully created Memory, Tool, and Router modules!")