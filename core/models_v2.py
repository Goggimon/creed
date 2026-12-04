from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store

MODEL_CATALOG_V2: list[dict[str, Any]] = [
    {"model": "qwen2.5:3b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 2.2, "context": 32768, "tier": "FAST", "tool_calling": True},
    {"model": "llama3.2:3b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 2.2, "context": 131072, "tier": "FAST", "tool_calling": True},
    {"model": "qwen2.5:7b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 4.7, "context": 32768, "tier": "STANDARD", "tool_calling": True},
    {"model": "qwen2.5-coder:7b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 4.7, "context": 32768, "tier": "DEEP", "tool_calling": True},
    {"model": "qwen3:8b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 5.2, "context": 32768, "tier": "DEEP", "tool_calling": True},
    {"model": "deepseek-r1:8b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 4.9, "context": 32768, "tier": "RESEARCH", "tool_calling": False},
    {"model": "llama3.1:8b", "runtime": "ollama", "quant": "Q4_K_M", "est_ram_gb": 4.9, "context": 131072, "tier": "STANDARD", "tool_calling": True},
]


class ModelRegistryV2:
    """
    CREED V4 Model Management Centre.
    Reports actual local runtime availability (Ollama, MLX, llama.cpp),
    stores real measured benchmarks (never fabricated), and supports
    benchmark-informed fallback selection.
    """

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    @staticmethod
    def detect_runtimes() -> list[dict[str, Any]]:
        return [
            {
                "name": "ollama",
                "installed": bool(shutil.which("ollama")),
                "path": shutil.which("ollama") or "",
                "status": "installed" if shutil.which("ollama") else "not_installed",
            },
            {
                "name": "mlx_lm",
                "installed": bool(shutil.which("mlx_lm.generate")),
                "path": shutil.which("mlx_lm.generate") or "",
                "status": "installed" if shutil.which("mlx_lm.generate") else "not_installed",
            },
            {
                "name": "llama.cpp",
                "installed": bool(shutil.which("llama-cli") or shutil.which("llama-server")),
                "path": shutil.which("llama-cli") or shutil.which("llama-server") or "",
                "status": "installed" if (shutil.which("llama-cli") or shutil.which("llama-server")) else "not_installed",
            },
        ]

    def record_benchmark(
        self,
        runtime: str,
        model: str,
        *,
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        ttft_ms: float = 0.0,
        tok_per_sec: float = 0.0,
        ram_mb: float = 0.0,
        tool_call_ok: bool = False,
    ) -> dict[str, Any]:
        if not (model or "").strip():
            raise ValueError("Model name is required for benchmark recording.")
        bid = f"bench_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO model_benchmarks
                        (id, runtime, model, prompt_tokens, output_tokens, ttft_ms, tok_per_sec, ram_mb, tool_call_ok, recorded_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        bid,
                        (runtime or "ollama").strip().lower(),
                        model.strip(),
                        max(0, int(prompt_tokens)),
                        max(0, int(output_tokens)),
                        max(0.0, float(ttft_ms)),
                        max(0.0, float(tok_per_sec)),
                        max(0.0, float(ram_mb)),
                        1 if tool_call_ok else 0,
                        now,
                    ),
                )
        return {
            "id": bid,
            "runtime": (runtime or "ollama").strip().lower(),
            "model": model.strip(),
            "ttft_ms": float(ttft_ms),
            "tok_per_sec": float(tok_per_sec),
            "ram_mb": float(ram_mb),
            "tool_call_ok": bool(tool_call_ok),
            "recorded_at": now,
        }

    def list_benchmarks(self, model: str = "", limit: int = 50) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            if model.strip():
                rows = conn.execute(
                    "SELECT * FROM model_benchmarks WHERE model = ? ORDER BY recorded_at DESC LIMIT ?",
                    (model.strip(), max(1, min(int(limit), 200))),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM model_benchmarks ORDER BY recorded_at DESC LIMIT ?",
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["tool_call_ok"] = bool(d.get("tool_call_ok", 0))
                out.append(d)
            return out

    def compare_models(self) -> list[dict[str, Any]]:
        """Aggregate real recorded benchmark averages per (runtime, model). Never fabricates numbers."""
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                """
                SELECT runtime, model,
                       COUNT(*) AS samples,
                       ROUND(AVG(ttft_ms), 2) AS avg_ttft_ms,
                       ROUND(AVG(tok_per_sec), 2) AS avg_tok_per_sec,
                       ROUND(AVG(ram_mb), 1) AS avg_ram_mb,
                       MAX(tool_call_ok) AS tool_call_verified,
                       MAX(recorded_at) AS last_recorded_at
                FROM model_benchmarks
                GROUP BY runtime, model
                ORDER BY avg_tok_per_sec DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def select_fallback_model(
        self,
        preferred: str,
        installed_models: list[str],
        *,
        require_tools: bool = False,
    ) -> Optional[str]:
        if preferred in installed_models:
            return preferred
        compared = self.compare_models()
        for row in compared:
            m = row["model"]
            if m in installed_models and (not require_tools or bool(row.get("tool_call_verified"))):
                return m
        return installed_models[0] if installed_models else None

    def get_snapshot(self, installed_models: Optional[list[str]] = None) -> dict[str, Any]:
        return {
            "runtimes": self.detect_runtimes(),
            "catalog": list(MODEL_CATALOG_V2),
            "installed_models": list(installed_models or []),
            "comparison": self.compare_models(),
            "recent_benchmarks": self.list_benchmarks(limit=20),
        }
