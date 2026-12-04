"""CREED V7 Complexity Analyzer & Dynamic Model Switcher.

Two-tier ultra-lightweight prompt complexity analysis:
- Tier 0 (<0.5 ms, 0 MB RAM): Deterministic scoring into LIGHT | STANDARD | CODING | HEAVY.
- Tier 1 (Optional, ~400 MB RAM): Uses an ultra-tiny local Ollama model (default `qwen2.5:0.5b`)
  ONLY when installed and enabled (`CREED_USE_LLM_COMPLEXITY_ANALYZER=true`), with a 2s timeout
  and instant fallback to Tier 0.

Then maps the chosen tier directly to the best installed local model so simple prompts like
"Explain Pythagoras" run fast on a light model while "Build me an app and audit it" automatically
switches to a 14B/coding/heavy reasoning model.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Optional

from config.settings import config

COMPLEXITY_TIERS = ("LIGHT", "STANDARD", "CODING", "HEAVY")

_HEAVY_PATTERNS = re.compile(
    r"\b(?:audit|architect|architecture|full[- ]?stack|from scratch|end[- ]?to[- ]?end|"
    r"build (?:me )?(?:a|an|this)|comprehensive|overhaul|redesign|multi[- ]?(?:step|agent|module)|"
    r"prove |proof of|derive |derivation|trade-?offs?|deep dive|security review|"
    r"compare and contrast|complete analysis|benchmark)\b",
    re.IGNORECASE,
)

_CODING_PATTERNS = re.compile(
    r"\b(?:code|coding|python|javascript|typescript|react|swift|rust|sql|html|css|"
    r"debug|refactor|bug|error|traceback|exception|unittest|pytest|function|class |"
    r"api |endpoint|script|algorithm|git |compile|repo|repository|app )\b",
    re.IGNORECASE,
)

_TOOL_NEED_PATTERNS = re.compile(
    r"\b(?:open |launch |close |folder|directory|downloads|documents|pdf|file|files|"
    r"rename|move |mkdir|backup|schedule|automation|bluetooth|battery|uptime|disk|"
    r"clipboard|remember |recall|remind |draft an email|calendar|shortcuts|run tests|"
    r"check my |list my |search my |organize my )\b",
    re.IGNORECASE,
)

_LIGHT_FACT_PATTERNS = re.compile(
    r"^(?:explain|define|what is|what's|who is|when was|meaning of|formula for|tell me about)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ComplexityAssessment:
    tier: str  # "LIGHT" | "STANDARD" | "CODING" | "HEAVY"
    reason: str
    needs_tools: bool
    latency_ms: float
    analyzer_source: str = "heuristic"  # "heuristic" | "llm_light"


def analyze_prompt_complexity(text: str, mode: str = "default") -> ComplexityAssessment:
    """Fast deterministic complexity classifier (<0.5 ms)."""
    t0 = time.monotonic()
    clean = (text or "").strip()
    words = clean.split()
    word_count = len(words)

    if mode == "jee":
        return ComplexityAssessment(
            tier="HEAVY",
            reason="JEE deep problem-solving mode",
            needs_tools=False,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    needs_tools = bool(_TOOL_NEED_PATTERNS.search(clean))
    has_heavy = bool(_HEAVY_PATTERNS.search(clean))
    has_coding = bool(_CODING_PATTERNS.search(clean))

    # Heavy: explicit heavy/audit/architecture/build-app cues, or coding + heavy, or very long multi-part prompts
    if has_heavy and (has_coding or word_count >= 7):
        return ComplexityAssessment(
            tier="HEAVY",
            reason="Heavy reasoning / architecture / audit directive",
            needs_tools=needs_tools,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    if has_heavy and word_count >= 5:
        return ComplexityAssessment(
            tier="HEAVY",
            reason="Deep analysis or multi-step synthesis",
            needs_tools=needs_tools,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    if has_coding:
        tier = "HEAVY" if word_count >= 28 else "CODING"
        return ComplexityAssessment(
            tier=tier,
            reason="Coding / debugging / implementation task",
            needs_tools=needs_tools,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    # Light: short explanations ("Explain Pythagoras"), definitions, greetings, quick Q&A without tools
    if not needs_tools and (word_count <= 10 or (_LIGHT_FACT_PATTERNS.match(clean) and word_count <= 14)):
        return ComplexityAssessment(
            tier="LIGHT",
            reason="Light conceptual question or quick lookup",
            needs_tools=False,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    if word_count >= 35:
        return ComplexityAssessment(
            tier="HEAVY",
            reason="Long multi-constraint prompt",
            needs_tools=needs_tools,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    return ComplexityAssessment(
        tier="STANDARD",
        reason="Standard reasoning or everyday tool task",
        needs_tools=needs_tools,
        latency_ms=(time.monotonic() - t0) * 1000.0,
    )


def _has_installed_model(target: str, installed_models: list[str]) -> Optional[str]:
    if not target or not installed_models:
        return None
    t = target.strip().lower()
    for m in installed_models:
        if m.strip().lower() == t:
            return m
    for m in installed_models:
        if m.strip().lower().startswith(t):
            return m
    return None


async def analyze_complexity_async(
    text: str,
    *,
    installed_models: Optional[list[str]] = None,
    endpoint: Optional[str] = None,
    mode: str = "default",
) -> ComplexityAssessment:
    """
    Use ultra-light local Ollama judge (`qwen2.5:0.5b` / `qwen2.5:1.5b`) when enabled & installed;
    otherwise return the <0.5 ms deterministic assessment immediately.
    """
    base = analyze_prompt_complexity(text, mode=mode)
    if mode == "jee" or not getattr(config, "use_llm_complexity_analyzer", True):
        return base

    installed = list(installed_models or [])
    judge_target = getattr(config, "complexity_model", "qwen2.5:0.5b")
    matched_judge = _has_installed_model(judge_target, installed)
    if not matched_judge:
        return base

    url = endpoint or config.ollama_endpoint
    t0 = time.monotonic()
    try:
        import httpx

        prompt = (
            "Classify the complexity of the user prompt into EXACTLY ONE word: "
            "LIGHT, STANDARD, CODING, or HEAVY.\n"
            "- LIGHT: simple definitions, short facts, greetings (e.g. 'Explain Pythagoras').\n"
            "- STANDARD: normal questions, summaries, single tool tasks.\n"
            "- CODING: writing/debugging/explaining code.\n"
            "- HEAVY: building apps, auditing, architecture, proofs, deep multi-step reasoning.\n"
            f"Prompt: {text[:320]}\nLabel:"
        )
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.post(
                url,
                json={
                    "model": matched_judge,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"num_predict": 8, "temperature": 0.0, "num_ctx": 512},
                },
            )
            resp.raise_for_status()
            raw = ((resp.json().get("message") or {}).get("content") or "").strip().upper()
            for label in ("HEAVY", "CODING", "STANDARD", "LIGHT"):
                if label in raw:
                    return ComplexityAssessment(
                        tier=label,
                        reason=f"Analyzed by {matched_judge} -> {label}",
                        needs_tools=base.needs_tools,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        analyzer_source="llm_light",
                    )
    except Exception:
        pass
    return base


def select_model_for_complexity(
    tier: str,
    installed_models: list[str],
    active_model: str,
) -> str:
    """Map LIGHT | STANDARD | CODING | HEAVY to the best installed local model."""
    t = (tier or "STANDARD").upper()
    light_pref = getattr(config, "light_model", "") or config.fast_model
    std_pref = getattr(config, "standard_model", "") or config.ollama_model
    code_pref = getattr(config, "coding_model", "") or "qwen2.5-coder:7b"
    heavy_pref = getattr(config, "heavy_model", "") or "qwen2.5:14b"

    table = {
        "LIGHT": [
            light_pref,
            config.fast_model,
            "qwen2.5:3b",
            "qwen2.5:7b",
            "llama3.2:3b",
            active_model,
        ],
        "STANDARD": [
            std_pref,
            "qwen2.5:7b",
            "qwen3:8b",
            "qwen2.5:3b",
            active_model,
        ],
        "CODING": [
            code_pref,
            "qwen2.5-coder:14b",
            "qwen2.5-coder:7b",
            "qwen2.5:14b",
            "qwen2.5:7b",
            active_model,
        ],
        "HEAVY": [
            heavy_pref,
            "qwen2.5:14b",
            "qwen2.5-coder:14b",
            config.reasoning_model,
            "qwen3:8b",
            "deepseek-r1:8b",
            "qwen2.5-coder:7b",
            "qwen2.5:7b",
            active_model,
        ],
    }
    candidates = table.get(t, table["STANDARD"])
    for cand in candidates:
        matched = _has_installed_model(cand, installed_models)
        if matched:
            return matched
    return active_model
