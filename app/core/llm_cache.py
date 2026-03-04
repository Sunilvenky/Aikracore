"""LLM Response Cache — in-memory TTL cache to avoid redundant LLM calls"""
import hashlib
import time
import logging
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)


class LLMCache:
    """Simple in-memory cache with TTL for LLM responses"""

    def __init__(self, ttl_seconds: int = 300, max_size: int = 500):
        self._store: Dict[str, Dict[str, Any]] = {}
        self.ttl = ttl_seconds
        self.max_size = max_size
        self.hits = 0
        self.misses = 0

    def _key(self, prompt: str, system_prompt: str, temperature: float, model: str) -> str:
        raw = f"{model}|{system_prompt}|{prompt}|{temperature}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def get(self, prompt: str, system_prompt: str = "", temperature: float = 0.7, model: str = "") -> Optional[str]:
        # Only cache deterministic calls (temperature == 0)
        if temperature > 0:
            return None
        key = self._key(prompt, system_prompt, temperature, model)
        entry = self._store.get(key)
        if entry and (time.time() - entry["ts"]) < self.ttl:
            self.hits += 1
            logger.debug(f"Cache HIT [{key}]")
            return entry["content"]
        self.misses += 1
        return None

    def set(self, prompt: str, system_prompt: str, temperature: float, model: str, content: str):
        if temperature > 0:
            return
        if len(self._store) >= self.max_size:
            # Evict oldest
            oldest = min(self._store, key=lambda k: self._store[k]["ts"])
            del self._store[oldest]
        key = self._key(prompt, system_prompt, temperature, model)
        self._store[key] = {"content": content, "ts": time.time()}

    def stats(self) -> Dict:
        return {"hits": self.hits, "misses": self.misses, "size": len(self._store), "ttl_s": self.ttl}

    def clear(self):
        self._store.clear()
        self.hits = 0
        self.misses = 0


# Global singleton
llm_cache = LLMCache(ttl_seconds=300, max_size=500)
