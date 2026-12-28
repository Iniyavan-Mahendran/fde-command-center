"""Reusable core primitives for FDE Command Center:
- Guardrails (PII redaction, prompt injection detection, policy checks)
- Multi-provider LLM gateway (Gemini, Groq, OpenRouter, Ollama, Deterministic + Bedrock/Azure/Vertex blueprint adapters)
- Structured trace/observability ledger (local SQLite/JSONL + optional Langfuse Cloud sink)
- Sliding-window rate limiter & daily quota guard
"""
