"""OpenRouter LLM Provider — with retry, streaming, function calling, and cache"""
import asyncio
import logging
import json
import httpx
from typing import Dict, List, Optional, Any, AsyncGenerator
from app.llm.base import BaseLLM, LLMResponse
from app.config import settings
from app.core.llm_cache import llm_cache

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BASE_DELAY = 1.5  # seconds, doubles each retry


class OpenRouterProvider(BaseLLM):
    """OpenRouter API provider — retry logic, streaming, function calling, caching"""

    def __init__(self):
        super().__init__(provider_name="openrouter")
        self.api_key = settings.openrouter_api_key
        self.model = settings.openrouter_model
        self.base_url = "https://openrouter.ai/api/v1"
        if not self.api_key:
            logger.warning("OpenRouter API key not configured")
        else:
            logger.info(f"OpenRouter initialized — model: {self.model}")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "AikraCore"
        }

    def _build_messages(self, prompt: str, system_prompt: Optional[str]) -> List[Dict]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

    # ─── Main generate with retry ─────────────────────────────────────
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = 1500,
        tools: Optional[List[Dict]] = None
    ) -> LLMResponse:
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured")

        # Cache check (only for deterministic calls)
        cached = llm_cache.get(prompt, system_prompt or "", temperature, self.model)
        if cached:
            return LLMResponse(content=cached, provider=self.provider_name, model=self.model)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._build_messages(prompt, system_prompt),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        last_error: Exception = Exception("Unknown error")
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers=self._headers(),
                        json=payload,
                        timeout=90.0
                    )
                    response.raise_for_status()
                    data = response.json()
                    choice = data["choices"][0]
                    message = choice["message"]

                    # ─── Handle function/tool calls ───────────────────
                    tool_calls_raw = message.get("tool_calls") or []
                    tool_calls_parsed = []
                    for tc in tool_calls_raw:
                        fn = tc.get("function", {})
                        try:
                            args = json.loads(fn.get("arguments", "{}"))
                        except json.JSONDecodeError:
                            args = {}
                        tool_calls_parsed.append({
                            "tool": fn.get("name"),
                            "params": args,
                            "call_id": tc.get("id")
                        })

                    content = message.get("content") or ""

                    # If tools were called but content is empty, summarise
                    if tool_calls_parsed and not content:
                        content = f"[Calling tools: {', '.join(t['tool'] for t in tool_calls_parsed)}]"

                    result = LLMResponse(
                        content=content,
                        provider=self.provider_name,
                        model=self.model,
                        usage=data.get("usage"),
                        raw_response=data,
                        tool_calls=tool_calls_parsed  # type: ignore[call-arg]
                    )

                    # Store in cache
                    llm_cache.set(prompt, system_prompt or "", temperature, self.model, content)
                    return result

            except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.ConnectError) as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    delay = RETRY_BASE_DELAY * (2 ** (attempt - 1))
                    logger.warning(f"LLM attempt {attempt} failed ({e}), retrying in {delay:.1f}s")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"LLM failed after {MAX_RETRIES} attempts: {e}")
                    raise last_error

        raise last_error

    # ─── Streaming (SSE) ──────────────────────────────────────────────
    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = 1500,
    ) -> AsyncGenerator[str, None]:
        """Yield token chunks as they arrive"""
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured")

        payload = {
            "model": self.model,
            "messages": self._build_messages(prompt, system_prompt),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=120.0,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        chunk = line[6:]
                        if chunk == "[DONE]":
                            break
                        try:
                            data = json.loads(chunk)
                            delta = data["choices"][0]["delta"].get("content", "")
                            if delta:
                                yield delta
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue

    async def embed(self, text: str) -> List[float]:
        raise NotImplementedError("Use a dedicated embedding provider")