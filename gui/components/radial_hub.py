# gui/components/radial_hub.py

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

try:
    from styles.design_tokens import INTELLIGENCE_STATES as CORE_STATE_THEMES
except ImportError:
    from gui.styles.design_tokens import INTELLIGENCE_STATES as CORE_STATE_THEMES


@dataclass
class SpatialAnchor:
    key: str
    sys_id: str
    title: str
    subtitle: str
    accent: str
    tab_index: int
    nx: float
    ny: float
    align_right: bool = False
    activity_heat: float = 0.0
    hover_anim: float = 0.0
    rect: QRectF = field(default_factory=QRectF)


class RadialHubWidget(QWidget):
    """
    CREED V7 Central Intelligence Core — 7-State Reactive Dot-Lattice & Signal Halo.
    Distinct functional states: Idle, Listening, Thinking, Executing, Waiting for Approval, Responding, Error.
    Adaptive frame rate (12.5 FPS idle -> 30 FPS active); automatically pauses timer when hidden.
    """

    node_clicked = Signal(int)

    def __init__(self, parent=None, compact: bool = True):
        super().__init__(parent)
        self.setMouseTracking(True)
        self._compact = bool(compact)
        self.setMinimumSize(460, 260 if self._compact else 400)

        self._raw_state = "Idle"
        self._status_detail = "Ready on Apple Silicon"
        self._phase = 0.0
        self._pulse_phase = 0.0
        self._audio_level = 0.0
        self._hovered_key = None
        self._last_t = time.monotonic()

        self._bg_cache = None
        self._bg_size = (0, 0)

        # Compact spherical dot lattice (18 x 26 = 442 points) — fluid on Apple Silicon
        self._lattice = []
        n_lat, n_lon = 18, 26
        for i in range(1, n_lat):
            phi = (i / n_lat) * math.pi
            sp, cp = math.sin(phi), math.cos(phi)
            lat_t = (cp + 1.0) * 0.5
            for j in range(n_lon):
                theta = (j / n_lon) * 2.0 * math.pi
                self._lattice.append((phi, theta, sp, cp, math.sin(theta), math.cos(theta), lat_t))

        # Kept for compatibility with node_pulse events
        self.nodes = [
            SpatialAnchor("CONVERSATION", "01", "Chat", "Ask anything", "#E03E3E", 1, 0.14, 0.30),
            SpatialAnchor("MEMORY", "02", "Workspace", "Study & Files", "#A3AAB6", 2, 0.14, 0.72),
            SpatialAnchor("AUTOMATION", "03", "Automations", "Routines & Tasks", "#F59E0B", 3, 0.86, 0.30, align_right=True),
            SpatialAnchor("SYSTEMS", "04", "Settings", "Models & System", "#D1D5DB", 4, 0.86, 0.72, align_right=True),
        ]

        self._hud_font = QFont("Menlo", 9.5, QFont.Bold)
        self._detail_font = QFont("SF Pro Text", 11)

        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _state_tuple(self) -> tuple[str, str, str, str, str]:
        entry = CORE_STATE_THEMES.get(self._raw_state, CORE_STATE_THEMES["Idle"])
        if len(entry) == 5:
            return entry
        return (entry[0], entry[1], entry[2], entry[3], "idle")

    def _sync_timer_cadence(self) -> None:
        _, _, _, _, mode = self._state_tuple()
        if mode in ("listening", "thinking", "executing", "responding"):
            target_ms = 33  # 30 FPS
        elif mode == "approval":
            target_ms = 50  # 20 FPS
        else:
            target_ms = 80  # ~12.5 FPS calm idle
        if self._timer.interval() != target_ms:
            self._timer.setInterval(target_ms)

    def showEvent(self, event):
        super().showEvent(event)
        self._last_t = time.monotonic()
        self._sync_timer_cadence()
        if not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._timer.isActive():
            self._timer.stop()

    def set_audio_level(self, level: float):
        self._audio_level = max(0.0, min(1.0, float(level)))

    def set_status_detail(self, detail: str):
        self._status_detail = (detail or "").strip() or "Ready"
        self.update()

    def set_core_state(self, state: str):
        self._raw_state = state if state in CORE_STATE_THEMES else "Idle"
        self._sync_timer_cadence()
        self.update()

    def pulse_node(self, key: str):
        for n in self.nodes:
            if n.key == key.upper():
                n.activity_heat = 1.0
        self.update()

    def _tick(self):
        now = time.monotonic()
        dt = min(0.08, max(0.005, now - self._last_t))
        self._last_t = now

        _, _, _, _, mode = self._state_tuple()
        speed_map = {
            "idle": 0.72,
            "listening": 1.7 + self._audio_level * 1.5,
            "thinking": 2.4,
            "executing": 2.8,
            "approval": 0.95,
            "responding": 1.9,
            "error": 0.35,
        }
        speed = speed_map.get(mode, 0.75)
        self._phase = (self._phase + dt * speed) % (2.0 * math.pi)
        self._pulse_phase = (self._pulse_phase + dt * 0.55) % 1.0
        self._audio_level *= max(0.0, 1.0 - dt * 7.0)
        self.update()

    def _build_bg_cache(self, w: int, h: int) -> QPixmap:
        pix = QPixmap(w, h)
        pix.fill(QColor("#090A0C"))
        p = QPainter()
        if not p.begin(pix):
            return pix
        try:
            p.setRenderHint(QPainter.Antialiasing)
            g = QRadialGradient(w * 0.5, h * 0.44, max(w, h) * 0.46)
            g.setColorAt(0.0, QColor(22, 25, 32, 130))
            g.setColorAt(1.0, QColor(9, 10, 12, 0))
            p.fillRect(0, 0, w, h, g)
        finally:
            p.end()
        return pix

    def _draw_state_halo(self, painter: QPainter, cx: float, cy: float, radius: float, mode: str, cg: QColor):
        painter.save()
        painter.setBrush(Qt.NoBrush)
        if mode == "listening":
            # Expanding concentric acoustic rings
            for i in range(3):
                prog = (self._pulse_phase + i * 0.33) % 1.0
                rr = radius * (1.05 + prog * (0.48 + self._audio_level * 0.25))
                col = QColor(cg)
                col.setAlpha(int(165 * (1.0 - prog)))
                painter.setPen(QPen(col, 1.5))
                painter.drawEllipse(QPointF(cx, cy), rr, rr)
        elif mode == "executing":
            # Directional orbital ticks indicating active tool execution
            ring_r = radius * 1.24
            col = QColor(cg)
            col.setAlpha(150)
            painter.setPen(QPen(col, 1.6))
            for k in range(12):
                ang = self._phase + (k * math.pi / 6.0)
                x1 = cx + math.cos(ang) * (ring_r - 5)
                y1 = cy + math.sin(ang) * (ring_r - 5)
                x2 = cx + math.cos(ang) * (ring_r + 5)
                y2 = cy + math.sin(ang) * (ring_r + 5)
                painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif mode == "approval":
            # Steady amber double-bracket halo signaling paused decision
            ring_r = radius * 1.26
            col = QColor("#F59E0B")
            col.setAlpha(int(140 + 80 * (0.5 + 0.5 * math.sin(self._phase * 2.0))))
            painter.setPen(QPen(col, 2.2))
            rect = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
            painter.drawArc(rect, 30 * 16, 120 * 16)
            painter.drawArc(rect, 210 * 16, 120 * 16)
        elif mode == "responding":
            # Smooth luminous outer ring
            ring_r = radius * (1.18 + 0.04 * math.sin(self._phase * 2.0))
            col = QColor(cg)
            col.setAlpha(125)
            painter.setPen(QPen(col, 1.4))
            painter.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
        elif mode == "error":
            # Muted dashed fracture ring
            ring_r = radius * 1.22
            col = QColor("#EF4444")
            col.setAlpha(155)
            pen = QPen(col, 1.6, Qt.DashLine)
            painter.setPen(pen)
            painter.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
        else:
            # Calm subtle horizon ring (idle / thinking)
            ring_r = radius * 1.20
            col = QColor(cg)
            col.setAlpha(55 if mode == "idle" else 115)
            painter.setPen(QPen(col, 1.0))
            painter.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
        painter.restore()

    def _draw_dot_core(self, painter: QPainter, cx: float, cy: float, radius: float):
        c1_hex, c2_hex, glow_hex, _, mode = self._state_tuple()
        c1, c2, cg = QColor(c1_hex), QColor(c2_hex), QColor(glow_hex)

        rad_g = QRadialGradient(cx, cy, radius * 1.5)
        ga = QColor(cg)
        ga.setAlpha(28 if mode != "error" else 36)
        rad_g.setColorAt(0.0, ga)
        rad_g.setColorAt(0.65, QColor(cg.red(), cg.green(), cg.blue(), 7))
        rad_g.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(rad_g)
        painter.drawEllipse(QPointF(cx, cy), radius * 1.5, radius * 1.5)

        self._draw_state_halo(painter, cx, cy, radius, mode, cg)

        t = self._phase
        amp_map = {
            "idle": 0.09,
            "listening": 0.16 + self._audio_level * 0.12,
            "thinking": 0.22,
            "executing": 0.18,
            "approval": 0.06,
            "responding": 0.14,
            "error": 0.04,
        }
        amp = amp_map.get(mode, 0.10)

        yaw = t * 0.48
        pitch = 0.30 + 0.09 * math.sin(t)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        cp_a, sp_a = math.cos(pitch), math.sin(pitch)
        dim_factor = 0.55 if mode == "error" else 1.0

        r1, g1, b1 = c1.red(), c1.green(), c1.blue()
        r2, g2, b2 = c2.red(), c2.green(), c2.blue()

        for phi, theta, sp, cp, st, ct, lat_t in self._lattice:
            deform = (
                1.0
                + amp * math.sin(3.0 * phi + 2.0 * theta - t)
                + (amp * 0.45) * math.cos(4.0 * theta - 2.0 * phi + t)
            )
            x = sp * ct * deform
            y = cp * deform
            z = sp * st * deform

            rx = x * cy_a + z * sy_a
            rz = -x * sy_a + z * cy_a
            ry = y * cp_a - rz * sp_a
            rz2 = y * sp_a + rz * cp_a

            depth = max(0.0, min(1.0, (rz2 + 1.2) / 2.4))
            persp = 3.0 / (3.0 - rz2 * 0.65)
            sx = cx + rx * radius * persp
            sy = cy + ry * radius * persp

            r = int(r1 * (1.0 - lat_t) + r2 * lat_t)
            g = int(g1 * (1.0 - lat_t) + g2 * lat_t)
            b = int(b1 * (1.0 - lat_t) + b2 * lat_t)
            alpha = int((36 + 210 * (depth ** 1.3)) * dim_factor)
            painter.setBrush(QColor(r, g, b, alpha))
            dot_r = (0.85 + 1.45 * depth) * persp
            painter.drawEllipse(QPointF(sx, sy), dot_r, dot_r)

    def paintEvent(self, event):
        painter = QPainter()
        if not painter.begin(self):
            return
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()

            if self._bg_cache is None or self._bg_size != (w, h):
                self._bg_cache = self._build_bg_cache(w, h)
                self._bg_size = (w, h)
            painter.drawPixmap(0, 0, self._bg_cache)

            cx = w * 0.5
            cy = h * 0.41
            core_r = max(56.0, min(92.0, min(w, h) * 0.28)) * (1.0 + 0.06 * self._audio_level)
            self._draw_dot_core(painter, cx, cy, core_r)

            _, _, glow_hex, state_lbl, _ = self._state_tuple()
            sc = QColor(glow_hex)
            sc.setAlpha(235)
            painter.setPen(sc)
            painter.setFont(self._hud_font)
            painter.drawText(
                QRectF(cx - 180, cy + core_r * 1.35, 360, 18),
                Qt.AlignCenter,
                state_lbl,
            )

            painter.setPen(QColor("#8B93A1"))
            painter.setFont(self._detail_font)
            painter.drawText(
                QRectF(cx - 240, cy + core_r * 1.35 + 20, 480, 20),
                Qt.AlignCenter,
                self._status_detail,
            )
        finally:
            painter.end()
