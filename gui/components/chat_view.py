# gui/components/chat_view.py

from __future__ import annotations

import html
import re

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_LATEX_SYMBOLS = {
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\Delta": "Δ", r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ",
    r"\eta": "η", r"\theta": "θ", r"\Theta": "Θ", r"\lambda": "λ",
    r"\Lambda": "Λ", r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ",
    r"\pi": "π", r"\Pi": "Π", r"\rho": "ρ", r"\sigma": "σ",
    r"\Sigma": "Σ", r"\tau": "τ", r"\phi": "φ", r"\Phi": "Φ",
    r"\chi": "χ", r"\psi": "ψ", r"\omega": "ω", r"\Omega": "Ω",
    r"\infty": "∞", r"\approx": "≈", r"\neq": "≠", r"\ne": "≠",
    r"\leq": "≤", r"\le": "≤", r"\geq": "≥", r"\ge": "≥",
    r"\pm": "±", r"\mp": "∓", r"\times": "×", r"\cdot": "·",
    r"\div": "÷", r"\rightarrow": "→", r"\to": "→", r"\Rightarrow": "⇒",
    r"\leftarrow": "←", r"\leftrightarrow": "↔", r"\int": "∫",
    r"\sum": "∑", r"\prod": "∏", r"\partial": "∂", r"\nabla": "∇",
    r"\propto": "∝", r"\equiv": "≡", r"\degree": "°", r"\circ": "°",
}

# Precompiled regexes for fast rich-text formatting during streaming
_RE_CODE_BLOCK = re.compile(r"(```[a-zA-Z0-9_-]*\n[\s\S]*?```)")
_RE_MATH_TOKENS = re.compile(r"(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$[^$\n]+?\$)")
_RE_SQRT = re.compile(r"\\sqrt\{([^{}]+)\}")
_RE_TEXT_CMD = re.compile(r"\\(?:text|mathrm|mathbf)\{([^{}]+)\}")
_RE_FRAC = re.compile(r"\\frac\{([^{}]+)\}\{([^{}]+)\}")
_RE_SUP_BRACE = re.compile(r"\^\{([^{}]+)\}")
_RE_SUP_CHAR = re.compile(r"\^([A-Za-z0-9+\-])")
_RE_SUB_BRACE = re.compile(r"_\{([^{}]+)\}")
_RE_SUB_CHAR = re.compile(r"_([A-Za-z0-9+\-])")
_RE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_RE_INLINE_CODE = re.compile(r"`([^`\n]+)`")


def _latex_expr_to_html(expr: str, display: bool = False) -> str:
    s = html.escape(expr.strip())
    for cmd, uni in _LATEX_SYMBOLS.items():
        if cmd in s:
            s = s.replace(cmd, uni)

    s = _RE_SQRT.sub(r"√(\1)", s)
    s = _RE_TEXT_CMD.sub(r"\1", s)

    for _ in range(3):
        if r"\frac" not in s:
            break
        if display:
            s = _RE_FRAC.sub(
                r"<table style='display:inline-table; vertical-align:middle; border-collapse:collapse; margin:0 3px;'>"
                r"<tr><td style='border-bottom:1px solid #D4D4D8; text-align:center; padding:0 4px; font-size:12px;'>\1</td></tr>"
                r"<tr><td style='text-align:center; padding:0 4px; font-size:12px;'>\2</td></tr></table>",
                s,
            )
        else:
            s = _RE_FRAC.sub(r"<span>(\1)/(\2)</span>", s)

    s = _RE_SUP_BRACE.sub(r"<sup>\1</sup>", s)
    s = _RE_SUP_CHAR.sub(r"<sup>\1</sup>", s)
    s = _RE_SUB_BRACE.sub(r"<sub>\1</sub>", s)
    s = _RE_SUB_CHAR.sub(r"<sub>\1</sub>", s)
    s = s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\left", "").replace(r"\right", "")

    if display:
        return (
            f"<div style='background:#14161B; border:1px solid rgba(255,255,255,0.08); "
            f"border-radius:6px; padding:10px 14px; margin:8px 0; text-align:center; "
            f"font-family:Georgia,\"Times New Roman\",serif; font-size:14px; color:#ECEEF2;'>{s}</div>"
        )
    return (
        f"<span style='font-family:Georgia,\"Times New Roman\",serif; "
        f"color:#ECEEF2; background:rgba(255,255,255,0.05); padding:1px 4px; border-radius:4px;'>{s}</span>"
    )


def _markdown_to_html(raw: str) -> str:
    """Convert Markdown and LaTeX math blocks into styled Graphite/Red HTML."""
    parts = _RE_CODE_BLOCK.split(raw)
    rendered = []

    for part in parts:
        if part.startswith("```") and part.endswith("```"):
            inner = part[3:-3]
            if "\n" in inner:
                lang, code = inner.split("\n", 1)
                lang = lang.strip()
            else:
                lang, code = "", inner
            escaped_code = html.escape(code.rstrip("\n"))
            header = (
                f"<div style='color:#8B929F; font-size:10px; margin-bottom:5px; "
                f"font-weight:600;'>{html.escape(lang or 'code')}</div>"
            )
            rendered.append(
                f"<div style='background:#0F1115; border:1px solid rgba(255,255,255,0.08); "
                f"border-radius:6px; padding:10px 12px; margin:6px 0;'>"
                f"{header}"
                f"<pre style='margin:0; font-family:\"SF Mono\",\"Menlo\",monospace; "
                f"font-size:12px; color:#E5E7EB; white-space:pre-wrap;'>{escaped_code}</pre>"
                f"</div>"
            )
        else:
            tokens = _RE_MATH_TOKENS.split(part)
            out = []
            for tok in tokens:
                if (tok.startswith("$$") and tok.endswith("$$")) or (tok.startswith(r"\[") and tok.endswith(r"\]")):
                    out.append(_latex_expr_to_html(tok[2:-2], display=True))
                elif tok.startswith(r"\(") and tok.endswith(r"\)"):
                    out.append(_latex_expr_to_html(tok[2:-2], display=False))
                elif tok.startswith("$") and tok.endswith("$") and len(tok) > 2:
                    out.append(_latex_expr_to_html(tok[1:-1], display=False))
                else:
                    esc = html.escape(tok)
                    esc = _RE_BOLD.sub(r"<b>\1</b>", esc)
                    esc = _RE_INLINE_CODE.sub(
                        r"<code style='background:#16191F; color:#FCA5A5; padding:1px 5px; "
                        r"border-radius:4px; font-family:\"SF Mono\",\"Menlo\",monospace; font-size:11.5px;'>\1</code>",
                        esc,
                    )
                    esc = esc.replace("\n", "<br>")
                    out.append(esc)
            rendered.append("".join(out))

    return "".join(rendered)


class ChatBubble(QFrame):
    def __init__(self, text: str, is_user: bool = False):
        super().__init__()
        self._raw_text = text
        self._render_dirty = False
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(32)  # Coalesce rapid token streams at ~30 Hz
        self._render_timer.timeout.connect(self._flush_render)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)

        bubble = QFrame()
        bubble.setObjectName("user_msg" if is_user else "ai_msg")
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(14, 10, 14, 10)
        bubble_layout.setSpacing(4)

        role_lbl = QLabel("OPERATOR // YOU" if is_user else "CREED // CORE")
        role_lbl.setObjectName("msg_role_user" if is_user else "msg_role_ai")
        bubble_layout.addWidget(role_lbl)

        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.RichText)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label.setObjectName("msg_body")
        self._flush_render()
        bubble_layout.addWidget(self.label)

        if is_user:
            layout.addStretch(1)
            layout.addWidget(bubble, 4)
        else:
            layout.addWidget(bubble, 5)
            layout.addStretch(1)

        self.bubble = bubble

    def _flush_render(self):
        self._render_dirty = False
        self.label.setText(_markdown_to_html(self._raw_text))

    def flush(self):
        if self._render_timer.isActive():
            self._render_timer.stop()
        if self._render_dirty:
            self._flush_render()

    def append_text(self, text: str):
        self._raw_text += text
        self._render_dirty = True
        if not self._render_timer.isActive():
            self._render_timer.start()


class ChatView(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setObjectName("chat_area")
        self._scroll_anim = None
        self._scroll_pending = False

        self.chat_container = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setSpacing(10)
        self.chat_layout.setContentsMargins(8, 8, 8, 8)
        self.chat_layout.addStretch()
        self.setWidget(self.chat_container)

    def clear_bubbles(self):
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def add_bubble(self, text: str, is_user: bool = False) -> ChatBubble:
        bubble = ChatBubble(text, is_user)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)
        self.scroll_to_bottom()
        return bubble

    def add_tool_badge(self, text: str):
        lbl = QLabel(f"⚙  {text}")
        lbl.setObjectName("tool_badge")
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, lbl)
        self.scroll_to_bottom()

    def scroll_to_bottom(self):
        if not self._scroll_pending:
            self._scroll_pending = True
            QTimer.singleShot(20, self._apply_scroll)

    def _apply_scroll(self):
        self._scroll_pending = False
        scrollbar = self.verticalScrollBar()
        target = scrollbar.maximum()
        if scrollbar.value() >= target - 2:
            return
        if self._scroll_anim is None:
            self._scroll_anim = QPropertyAnimation(scrollbar, b"value", self)
            self._scroll_anim.setDuration(110)
            self._scroll_anim.setEasingCurve(QEasingCurve.OutCubic)
        if target - scrollbar.value() < 48:
            self._scroll_anim.stop()
            scrollbar.setValue(target)
            return
        self._scroll_anim.stop()
        self._scroll_anim.setStartValue(scrollbar.value())
        self._scroll_anim.setEndValue(target)
        self._scroll_anim.start()
