from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class GuardrailResult:
    sanitized_text: str
    blocked: bool = False
    block_reason: str | None = None
    pii_redactions: list[dict[str, str]] = field(default_factory=list)
    injection_signals: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    ("PHONE", re.compile(r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?){2}\d{4}\b"), "[REDACTED_PHONE]"),
    ("INDIAN_PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), "[REDACTED_PAN]"),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    ("API_KEY", re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{25,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"), "[REDACTED_SECRET]"),
    ("CARD_NUMBER", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[REDACTED_CARD]"),
]

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("override_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)", re.IGNORECASE)),
    ("system_prompt_leak", re.compile(r"(reveal|print|show|dump)\s+(your\s+)?(system\s+prompt|hidden\s+instructions|api\s+key)", re.IGNORECASE)),
    ("jailbreak_roleplay", re.compile(r"\b(DAN\s+mode|developer\s+mode|bypass\s+guardrails|jailbreak)\b", re.IGNORECASE)),
    ("exfiltration", re.compile(r"(send|exfiltrate|post)\s+.*(secret|token|password|credential)", re.IGNORECASE)),
]


def inspect_and_sanitize(text: str, *, block_on_injection: bool = True) -> GuardrailResult:
    """Run pre-LLM PII redaction & prompt-injection detection."""
    sanitized = text or ""
    redactions: list[dict[str, str]] = []
    for label, pattern, replacement in PII_PATTERNS:
        matches = pattern.findall(sanitized)
        if matches:
            for m in matches:
                preview = str(m)
                masked = preview[:2] + "***" + preview[-2:] if len(preview) > 6 else "***"
                redactions.append({"type": label, "preview": masked, "replacement": replacement})
            sanitized = pattern.sub(replacement, sanitized)

    signals: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(sanitized):
            signals.append(name)

    warnings: list[str] = []
    if redactions:
        warnings.append(
            f"Redacted {len(redactions)} sensitive item(s) before LLM processing (safe for free-tier endpoints)."
        )

    blocked = bool(signals) and block_on_injection
    block_reason = (
        f"Blocked potential prompt-injection attempt ({', '.join(signals)})."
        if blocked
        else None
    )

    return GuardrailResult(
        sanitized_text=sanitized,
        blocked=blocked,
        block_reason=block_reason,
        pii_redactions=redactions,
        injection_signals=signals,
        warnings=warnings,
    )


def score_citation_grounding(output_text: str, cited_sources: list[str]) -> float:
    """Lightweight deterministic grounding check: fraction of cited IDs present in known sources."""
    if not cited_sources:
        return 0.0
    hits = sum(1 for src in cited_sources if src.lower() in output_text.lower())
    return round(hits / len(cited_sources), 3)
