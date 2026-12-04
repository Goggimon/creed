"""CREED V7 Visual Design System — 'Obsidian Telemetry' Centralized Tokens."""

from __future__ import annotations

DESIGN_DIRECTION = "Obsidian Telemetry"

COLORS = {
    # Matte Stepped Obsidian Surfaces
    "bg_canvas": "#090A0C",
    "bg_rail": "#101216",
    "bg_surface": "#14171D",
    "bg_elevated": "#1A1E26",
    "bg_hover": "#222732",
    # Hairline Borders
    "border_subtle": "rgba(255, 255, 255, 0.07)",
    "border_default": "rgba(255, 255, 255, 0.11)",
    "border_strong": "rgba(255, 255, 255, 0.18)",
    "border_accent": "rgba(224, 62, 62, 0.55)",
    # Controlled Crimson Signal Accent
    "accent_primary": "#E03E3E",
    "accent_bright": "#F05252",
    "accent_muted": "#991B1B",
    "accent_tint": "rgba(224, 62, 62, 0.13)",
    # High-Contrast Neutral Typography
    "text_primary": "#F1F3F5",
    "text_secondary": "#A3AAB6",
    "text_muted": "#767E8C",
    "text_inverse": "#090A0C",
    # Semantic Status
    "status_ok": "#10B981",
    "status_warn": "#F59E0B",
    "status_exec": "#38BDF8",
    "status_error": "#EF4444",
    # Backward-compatible aliases
    "bg_obsidian": "#090A0C",
    "bg_graphite": "#101216",
    "bg_charcoal": "#14171D",
    "accent_red": "#E03E3E",
    "accent_red_bright": "#F05252",
    "accent_red_muted": "#991B1B",
    "accent_red_tint": "rgba(224, 62, 62, 0.13)",
}

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
}

RADII = {
    "xs": 4,
    "sm": 6,
    "md": 8,
    "lg": 12,
    "window": 14,
}

TYPOGRAPHY = {
    "sans": '-apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", sans-serif',
    "display": '"SF Pro Display", -apple-system, sans-serif',
    "mono": '"SF Mono", "Menlo", monospace',
}

ANIMATION_MS = {
    "fast": 120,
    "normal": 180,
    "slow": 280,
}

# 7 Canonical Functional Intelligence Core States + Backend Aliases
# Tuple: (primary_hex, secondary_hex, glow_hex, human_label, visual_mode)
INTELLIGENCE_STATES = {
    # 7 Primary V7 States
    "Idle": ("#9CA3AF", "#4B5563", "#E03E3E", "READY · LOCAL", "idle"),
    "Listening": ("#ECFDF5", "#10B981", "#10B981", "LISTENING · VOICE", "listening"),
    "Thinking": ("#F05252", "#991B1B", "#E03E3E", "THINKING", "thinking"),
    "Executing": ("#38BDF8", "#E03E3E", "#38BDF8", "EXECUTING TOOLS", "executing"),
    "Waiting for Approval": ("#FBBF24", "#D97706", "#F59E0B", "WAITING FOR APPROVAL", "approval"),
    "Responding": ("#F1F3F5", "#E03E3E", "#F05252", "RESPONDING", "responding"),
    "Error": ("#FCA5A5", "#7F1D1D", "#EF4444", "NEEDS ATTENTION", "error"),
    # Compatible Backend Aliases
    "Recording": ("#FCA5A5", "#E03E3E", "#EF4444", "LISTENING · AUDIO", "listening"),
    "Processing": ("#F05252", "#991B1B", "#E03E3E", "THINKING", "thinking"),
    "Reasoning": ("#F87171", "#991B1B", "#F05252", "DEEP REASONING", "thinking"),
    "Planning": ("#38BDF8", "#E03E3E", "#38BDF8", "PLANNING STEPS", "executing"),
    "Awaiting Approval": ("#FBBF24", "#D97706", "#F59E0B", "WAITING FOR APPROVAL", "approval"),
    "Verifying": ("#D1D5DB", "#10B981", "#10B981", "VERIFYING RESULT", "executing"),
    "Completed": ("#34D399", "#059669", "#10B981", "COMPLETED", "idle"),
    "Speaking": ("#F1F3F5", "#9CA3AF", "#F1F3F5", "RESPONDING · VOICE", "responding"),
    "Interrupted": ("#FBBF24", "#9CA3AF", "#F59E0B", "STOPPED", "idle"),
    "Retrying Connection": ("#767E8C", "#374151", "#F59E0B", "RECONNECTING", "error"),
    "Stopped": ("#9CA3AF", "#4B5563", "#F59E0B", "STOPPED", "idle"),
}
