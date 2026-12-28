# Responsible AI & OWASP LLM Top 10 Threat Model

| Threat | Mitigation Implemented |
|---|---|
| **LLM01 Prompt Injection** | Pre-LLM regex/policy blocker short-circuits LangGraph via conditional edge (`blocked_end`). |
| **LLM02 Sensitive Information Disclosure** | Automatic pre-LLM masking for email, phone, Indian PAN, SSN, credit card, and API key patterns (`[REDACTED_*]`). Important when free-tier providers may log prompts. |
| **LLM06 Excessive Agency** | Read-only MCP tools + mandatory **Human-in-the-Loop Architect Approval Gate** before execution. |
| **LLM09 Overreliance / Hallucination** | Automated citation grounding check verifies cited document IDs exist in retrieved Hybrid RAG sources. |
| **LLM10 Unbounded Consumption** | Per-IP sliding-window rate limiter + `MAX_DAILY_LLM_CALLS` circuit breaker + deterministic replay fallback. |
