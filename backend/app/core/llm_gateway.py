from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    is_live: bool


class CloudAdapterNotConfiguredError(RuntimeError):
    """Raised when an enterprise cloud adapter blueprint is requested without live credentials."""


class LLMGateway:
    """Multi-provider LLM gateway engineered for $0 free-tier live demos + enterprise portability.

    Live free-tier providers:
      - Google Gemini API (AI Studio)
      - Groq (OpenAI-compatible fast open-weights)
      - OpenRouter (:free models)
      - Ollama (local offline)
      - deterministic (zero-key fallback so demos never break)

    Blueprint adapters (architectural portability — disabled without credentials):
      - aws_bedrock
      - azure_openai
      - gcp_vertex
    """

    def __init__(self) -> None:
        self._daily_calls = 0
        self._daily_reset_day = time.strftime("%Y-%m-%d")

    def _roll_day(self) -> None:
        today = time.strftime("%Y-%m-%d")
        if today != self._daily_reset_day:
            self._daily_reset_day = today
            self._daily_calls = 0

    def available_providers(self) -> dict[str, Any]:
        return {
            "gemini": bool(os.getenv("GEMINI_API_KEY")),
            "groq": bool(os.getenv("GROQ_API_KEY")),
            "openrouter": bool(os.getenv("OPENROUTER_API_KEY")),
            "ollama": bool(os.getenv("OLLAMA_ENABLED", "").lower() == "true"),
            "deterministic": True,
            "blueprints": {
                "aws_bedrock": {"configured": False, "status": "blueprint_only"},
                "azure_openai": {"configured": False, "status": "blueprint_only"},
                "gcp_vertex": {"configured": False, "status": "blueprint_only"},
            },
        }

    def resolve_provider(self, requested: str | None = None, byo_key: str | None = None) -> str:
        choice = (requested or os.getenv("LLM_PROVIDER", "auto")).lower().strip()
        if choice in ("deterministic", "demo"):
            return "deterministic"
        if choice in ("aws_bedrock", "azure_openai", "gcp_vertex"):
            raise CloudAdapterNotConfiguredError(
                f"{choice} is included as an enterprise adapter blueprint; "
                "configure cloud credentials or select gemini/groq/openrouter/deterministic."
            )
        if byo_key and choice in ("gemini", "groq", "openrouter"):
            return choice
        if choice == "gemini" and os.getenv("GEMINI_API_KEY"):
            return "gemini"
        if choice == "groq" and os.getenv("GROQ_API_KEY"):
            return "groq"
        if choice == "openrouter" and os.getenv("OPENROUTER_API_KEY"):
            return "openrouter"
        if choice == "ollama" and os.getenv("OLLAMA_ENABLED", "").lower() == "true":
            return "ollama"
        # Auto fallback chain (strictly $0)
        if os.getenv("GEMINI_API_KEY"):
            return "gemini"
        if os.getenv("GROQ_API_KEY"):
            return "groq"
        if os.getenv("OPENROUTER_API_KEY"):
            return "openrouter"
        return "deterministic"

    def _check_quota(self) -> bool:
        self._roll_day()
        cap = int(os.getenv("MAX_DAILY_LLM_CALLS", "150"))
        if self._daily_calls >= cap:
            return False
        self._daily_calls += 1
        return True

    @staticmethod
    def _approx_tokens(text: str) -> int:
        return max(1, len(text) // 4)

    async def _call_single(
        self,
        resolved: str,
        prompt: str,
        system: str,
        max_tokens: int,
        byo_key: str | None,
    ) -> tuple[str, str]:
        if resolved == "gemini":
            api_key = byo_key or os.environ["GEMINI_API_KEY"]
            model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    url,
                    params={"key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
        elif resolved in ("groq", "openrouter"):
            if resolved == "groq":
                api_key = byo_key or os.environ["GROQ_API_KEY"]
                model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
                url = "https://api.groq.com/openai/v1/chat/completions"
            else:
                api_key = byo_key or os.environ["OPENROUTER_API_KEY"]
                model = os.getenv("OPENROUTER_MODEL", "openrouter/free")
                url = "https://openrouter.ai/api/v1/chat/completions"
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": prompt},
                        ],
                        "max_tokens": max_tokens,
                        "temperature": 0.2,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"].get("content")
        else:
            base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    f"{base}/api/generate",
                    json={"model": model, "system": system, "prompt": prompt, "stream": False},
                )
                resp.raise_for_status()
                text = resp.json().get("response")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Empty response from {resolved}/{model}")
        return text.strip(), model

    async def generate(
        self,
        prompt: str,
        *,
        system: str = "You are a senior enterprise AI architect.",
        provider: str | None = None,
        byo_key: str | None = None,
        fallback_text: str = "",
        max_tokens: int = 700,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        requested = (provider or os.getenv("LLM_PROVIDER", "auto")).lower().strip()
        try:
            resolved = self.resolve_provider(provider, byo_key=byo_key)
        except CloudAdapterNotConfiguredError:
            resolved = "deterministic"

        if resolved == "deterministic" or not self._check_quota():
            latency = int((time.perf_counter() - t0) * 1000) + 18
            return LLMResponse(
                text=fallback_text,
                provider="deterministic",
                model="fde-replay-v1",
                latency_ms=latency,
                input_tokens=self._approx_tokens(system + prompt),
                output_tokens=self._approx_tokens(fallback_text),
                estimated_cost_usd=0.0,
                is_live=False,
            )

        candidates = [resolved]
        if requested == "auto" and not byo_key:
            for alt in ("gemini", "groq", "openrouter"):
                if alt not in candidates and os.getenv(f"{alt.upper()}_API_KEY"):
                    candidates.append(alt)

        for cand in candidates:
            try:
                text, model = await self._call_single(cand, prompt, system, max_tokens, byo_key)
                latency = int((time.perf_counter() - t0) * 1000)
                return LLMResponse(
                    text=text,
                    provider=cand,
                    model=model,
                    latency_ms=latency,
                    input_tokens=self._approx_tokens(system + prompt),
                    output_tokens=self._approx_tokens(text),
                    estimated_cost_usd=0.0,  # Free tier / local
                    is_live=True,
                )
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
                continue

        # Graceful fallback ensures zero broken demos on rate limits or network blips
        latency = int((time.perf_counter() - t0) * 1000)
        return LLMResponse(
            text=fallback_text,
            provider="deterministic_fallback",
            model="fde-replay-v1",
            latency_ms=latency,
            input_tokens=self._approx_tokens(system + prompt),
            output_tokens=self._approx_tokens(fallback_text),
            estimated_cost_usd=0.0,
            is_live=False,
        )


class BedrockAdapterBlueprint:
    """Reference AWS Bedrock adapter (matches production boto3 Converse API signature).
    Intentionally not invoked in $0 portfolio deployments.
    """

    def __init__(self, model_id: str | None = None, region: str = "ap-south-1") -> None:
        self.model_id = model_id or os.getenv("AWS_BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
        self.region = region

    def invoke_converse(self, system: str, prompt: str) -> dict[str, Any]:
        raise CloudAdapterNotConfiguredError(
            f"Blueprint adapter for AWS Bedrock ({self.model_id} in {self.region}). "
            "Deploy infra/terraform/aws-bedrock-blueprint with an active AWS account to enable."
        )
