# intelligence/complexity_classifier.py
from __future__ import annotations

import re
import time
from dataclasses import dataclass

VALID_STRATEGIES = ("FAST", "STANDARD", "DEEP", "RESEARCH", "EXECUTION", "RECOVERY")

_GREETING_ONLY = re.compile(
    r"^(?:hi|hello|hey|thanks|thank you|ok|okay|yes|no|bye|good morning|good night)[!.\s]*$",
    re.IGNORECASE,
)

_SIMPLE_COMMAND = re.compile(
    r"^(?:stop|pause|play|next|previous|skip|mute|unmute|"
    r"what time|what's the time|open \w+|close \w+|"
    r"turn (?:on|off)|volume (?:up|down)|set volume)\b",
    re.IGNORECASE,
)

_RECOVERY_MARKERS = re.compile(
    r"\b(?:retry|recover|recovery|rollback|undo last|repair|why did .{1,40} fail|"
    r"failed step|fix the error|resume failed|uncertain task)\b",
    re.IGNORECASE,
)

_RESEARCH_MARKERS = re.compile(
    r"\b(?:research|compare|contrast|benchmark|evaluate|literature|"
    r"summarize (?:everything|the pdf|my files|documents|reports)|"
    r"extract tables|compare documents|synthesi[sz]e)\b",
    re.IGNORECASE,
)

_DEEP_MARKERS = re.compile(
    r"\b(?:architect|architecture|design|debug|optimize|refactor|derive|prove|"
    r"strategy|trade-?off|audit|codebase|syntax check|run tests|"
    r"integral|derivative|differential|thermodynamics|equilibrium|kinetics|"
    r"circuit|quantum|algorithm|complexity|jee|calculus|electrochemistry)\b",
    re.IGNORECASE,
)

_REASONING_MARKERS = re.compile(
    r"\b(?:explain|why|how does|how do|compare|contrast|derive|prove|analyze|analyse|"
    r"design|architect|debug|optimize|refactor|strategy|trade-?off|"
    r"integral|derivative|differential|thermodynamics|equilibrium|kinetics|"
    r"circuit|quantum|algorithm|complexity|jee|calculus|electrochemistry)\b",
    re.IGNORECASE,
)

_BACKGROUND_MARKERS = re.compile(
    r"\b(?:research|audit|write a (?:script|program|file|report)|create a (?:file|folder|directory|project|workflow)|"
    r"organize (?:my )?(?:downloads|documents|files|folder)|"
    r"search my files|find all|scan|summarize (?:everything|the pdf|my files|documents)|build a|run python|execute script|"
    r"in the background|background task|as a task)\b",
    re.IGNORECASE,
)

_TOOL_ACTION_MARKERS = re.compile(
    r"\b(?:downloads|documents|folder|directory|pdf|file|files|rename|move|mkdir|"
    r"notify|notification|remember|recall|bluetooth|battery|uptime|app|open|close|"
    r"grep|shortcut|shortcuts|desktop|backup|schedule|automation)\b",
    re.IGNORECASE,
)


@dataclass
class ClassificationResult:
    path: str  # "instant" | "intelligent" | "background" (backward-compatible)
    reason: str
    latency_ms: float
    needs_tools: bool = False
    allow_background_tools: bool = False
    strategy: str = "STANDARD"  # "FAST" | "STANDARD" | "DEEP" | "RESEARCH" | "EXECUTION" | "RECOVERY"


def classify_complexity(text: str, mode: str = "default") -> ClassificationResult:
    t0 = time.monotonic()
    clean = (text or "").strip()

    if not clean or len(clean) < 2:
        return ClassificationResult(
            path="instant",
            reason="Empty or noise transcript",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=False,
            allow_background_tools=False,
            strategy="FAST",
        )

    if mode == "jee":
        return ClassificationResult(
            path="intelligent",
            reason="JEE scientific workstation mode",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=False,
            allow_background_tools=False,
            strategy="DEEP",
        )

    if _RECOVERY_MARKERS.search(clean):
        return ClassificationResult(
            path="intelligent",
            reason="Error recovery, rollback, or failed-task remediation",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=True,
            allow_background_tools=True,
            strategy="RECOVERY",
        )

    if _BACKGROUND_MARKERS.search(clean):
        if _RESEARCH_MARKERS.search(clean):
            strategy = "RESEARCH"
        elif _DEEP_MARKERS.search(clean):
            strategy = "DEEP"
        else:
            strategy = "EXECUTION"
        return ClassificationResult(
            path="background",
            reason="Multi-step tool/file/research directive",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=True,
            allow_background_tools=True,
            strategy=strategy,
        )

    if _REASONING_MARKERS.search(clean) or ("?" in clean and len(clean.split()) >= 8):
        if _RESEARCH_MARKERS.search(clean):
            strategy = "RESEARCH"
        elif _DEEP_MARKERS.search(clean):
            strategy = "DEEP"
        else:
            strategy = "STANDARD"
        return ClassificationResult(
            path="intelligent",
            reason="Complex reasoning, planning, or explanation",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=True,
            allow_background_tools=True,
            strategy=strategy,
        )

    if _GREETING_ONLY.match(clean):
        return ClassificationResult(
            path="instant",
            reason="Simple greeting or acknowledgement",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=False,
            allow_background_tools=False,
            strategy="FAST",
        )

    if _SIMPLE_COMMAND.search(clean):
        return ClassificationResult(
            path="instant",
            reason="Direct device/media command",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=True,
            allow_background_tools=False,
            strategy="EXECUTION",
        )

    if _TOOL_ACTION_MARKERS.search(clean):
        return ClassificationResult(
            path="intelligent",
            reason="Tool/file/system action directive",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            needs_tools=True,
            allow_background_tools=True,
            strategy="EXECUTION",
        )

    return ClassificationResult(
        path="instant",
        reason="Short conversational turn",
        latency_ms=(time.monotonic() - t0) * 1000.0,
        needs_tools=False,
        allow_background_tools=False,
        strategy="FAST",
    )
