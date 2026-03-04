"""Execution Logger - Persists each orchestrator run to SQLite for history & replay"""
import sqlite3
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

DB_PATH = "logs/executions.db"


class ExecutionLogger:
    def __init__(self):
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                id          TEXT PRIMARY KEY,
                user_id     TEXT,
                tenant_id   TEXT,
                agent       TEXT,
                message     TEXT,
                response    TEXT,
                tool_calls  TEXT,
                sub_agents  TEXT,
                success     INTEGER,
                error       TEXT,
                model       TEXT,
                duration_ms INTEGER,
                created_at  TEXT
            )
        """)
        conn.commit()
        conn.close()

    def save(self, run_id: str, data: Dict[str, Any]):
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.execute("""
                INSERT OR REPLACE INTO executions
                (id, user_id, tenant_id, agent, message, response, tool_calls, sub_agents, success, error, model, duration_ms, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                run_id,
                data.get("user_id", ""),
                data.get("tenant_id", ""),
                data.get("agent", ""),
                data.get("message", "")[:2000],
                data.get("response", "")[:5000],
                json.dumps(data.get("tool_calls") or []),
                json.dumps(data.get("sub_agents") or []),
                1 if data.get("success") else 0,
                data.get("error", ""),
                data.get("model", ""),
                data.get("duration_ms", 0),
                datetime.utcnow().isoformat()
            ))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"ExecutionLogger save error: {e}")

    def list_recent(self, limit: int = 50, tenant_id: Optional[str] = None) -> List[Dict]:
        try:
            conn = sqlite3.connect(DB_PATH)
            if tenant_id:
                rows = conn.execute(
                    "SELECT * FROM executions WHERE tenant_id=? ORDER BY created_at DESC LIMIT ?",
                    (tenant_id, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM executions ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            cols = [d[0] for d in conn.execute("SELECT * FROM executions LIMIT 0").description or []]
            conn.close()
            result = []
            for row in rows:
                d = dict(zip(cols, row))
                d["tool_calls"] = json.loads(d.get("tool_calls") or "[]")
                d["sub_agents"] = json.loads(d.get("sub_agents") or "[]")
                result.append(d)
            return result
        except Exception as e:
            logger.error(f"ExecutionLogger list error: {e}")
            return []

    def get(self, run_id: str) -> Optional[Dict]:
        try:
            conn = sqlite3.connect(DB_PATH)
            row = conn.execute("SELECT * FROM executions WHERE id=?", (run_id,)).fetchone()
            if not row:
                return None
            cols = [d[0] for d in conn.execute("SELECT * FROM executions LIMIT 0").description or []]
            conn.close()
            d = dict(zip(cols, row))
            d["tool_calls"] = json.loads(d.get("tool_calls") or "[]")
            d["sub_agents"] = json.loads(d.get("sub_agents") or "[]")
            return d
        except Exception as e:
            logger.error(f"ExecutionLogger get error: {e}")
            return None
