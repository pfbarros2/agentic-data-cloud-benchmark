"""OpenAI-compatible client for NVIDIA Integrate API.

Reads the API key from NVIDIA_API_KEY env var or ~/.secrets/nvidia_api_key.
Never prints or logs the API key.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import httpx

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1/chat/completions"


def load_nvidia_api_key() -> str:
    env_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if env_key:
        return env_key
    secret_path = Path.home() / ".secrets" / "nvidia_api_key"
    if secret_path.exists():
        return secret_path.read_text(encoding="utf-8").strip()
    raise RuntimeError("NVIDIA API key not found in NVIDIA_API_KEY or ~/.secrets/nvidia_api_key")


class NvidiaChatClient:
    """Minimal resilient chat-completions client with OpenAI tool-calling support."""

    def __init__(self, api_key: str | None = None, timeout_s: float = 120.0) -> None:
        self._api_key = api_key or load_nvidia_api_key()
        self._client = httpx.Client(timeout=timeout_s)

    def close(self) -> None:
        self._client.close()

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        retries: int = 3,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        last_err: Exception | None = None
        for attempt in range(retries):
            t0 = time.perf_counter()
            try:
                resp = self._client.post(NVIDIA_BASE_URL, headers=headers, json=payload)
                elapsed = time.perf_counter() - t0
                if resp.status_code == 200:
                    data = resp.json()
                    data["_elapsed_s"] = round(elapsed, 3)
                    return data
                if resp.status_code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                    time.sleep(2.0 * (attempt + 1))
                    continue
                raise RuntimeError(f"NVIDIA API HTTP {resp.status_code}: {resp.text[:300]}")
            except Exception as exc:
                last_err = exc
                if attempt + 1 < retries:
                    time.sleep(2.0 * (attempt + 1))
                    continue
                raise
        raise RuntimeError(f"NVIDIA API call failed after {retries} attempts: {last_err}")
