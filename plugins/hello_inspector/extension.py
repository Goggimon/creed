from __future__ import annotations

import platform
from datetime import datetime


def ext_creed_health() -> str:
    """Read-only reference extension tool reporting host runtime health."""
    return (
        f"hello_inspector OK | host={platform.system()} {platform.machine()} | "
        f"python={platform.python_version()} | time={datetime.now().isoformat(timespec='seconds')}"
    )


def register(registrar) -> None:
    registrar.register(
        name="ext_creed_health",
        description="Reference local extension tool returning host runtime health (read-only).",
        parameters={"type": "object", "properties": {}},
        handler=ext_creed_health,
        capabilities=["read_only"],
        side_effect="read_only",
        requires_approval=False,
    )
