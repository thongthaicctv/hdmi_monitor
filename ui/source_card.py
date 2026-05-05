"""
ui/source_card.py
Widget hiển thị thông tin một nguồn HDMI.
"""
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF, QFont
from PyQt6.QtCore import QPointF
import math

from core.signal_engine import (
    SourceState, SIGNAL_GOOD, SIGNAL_DEGRADED, SIGNAL_LOST, SIGNAL_NONE,
    SIGNAL_COLOR, SIGNAL_LABEL, GROUP_NAMES
)

GROUP_COLORS = ["#00d4ff", "#aa44ff", "#00ff88", "#ffaa00"]


# ── Mini sparkline ─────────────────────────────────────────────────────────────
class SparkLine(QFrame):
    def __init__(self, color: str = "#00d4ff", height: int = 28, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._data: list[float] = [0.0] * 60
        self._color = QColor(color)

    def update_data(self, data: list[float], color: str = None):
        self._data = list(data)
        if color:
            self._color = QColor(color)
        self.update()

    def paintEvent(self, _):
        if not self._data:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        mx = max(self._data) or 1
        n  = len(self._data)
        step = w / max(n - 1, 1)

        pen = QPen(self._color, 1.4)
        p.setPen(pen)

        pts = QPolygonF()
        for i, v in enumerate(self._data):
            x = i * step
            y = h - (v / mx) * (h - 4) - 2
            pts.append(QPointF(x, y))
        p.drawPolyline(pts)


# ── Signal badge ───────────────────────────────────────────────────────────────
class SignalBadge(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedWidth(52)
        self.set_signal(SIGNAL_NONE)

    def set_signal(self, sig: str):
        color = SIGNAL_COLOR.get(sig, "#334455")
        label = SIGNAL_LABEL.get(sig, "IDLE")
        self.setText(label)
        self.setStyleSheet(f"""
            QLabel {{
                color: {color};
                border: 1px solid {color}66;
                border-radius: 2px;
                background: {color}22;
                padding: 1px 4px;
                letter-spacing: 2px;
            }}
        """)


# ── VU meter (2 bars) ──────────────────────────────────────────────────────────
class VUMeter(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 30)
        self._level = 0.0

    def set_level(self, v: float):
        self._level = min(v, 100.0)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        bar_w = 6
        gap   = 2
        pct   = self._level / 100.0
        color = QColor(
            "#ff3355" if self._level > 88 else
            "#ffaa00" if self._level > 65 else "#aa44ff"
        )
        for i in range(2):
            x   = i * (bar_w + gap)
            bh  = int(h * pct * (0.85 + (0.15 if i == 0 else -0.05)))
            bh  = max(0, min(bh, h))
            p.fillRect(x, 0,  bar_w, h,      QColor("#111111"))
            p.fillRect(x, h - bh, bar_w, bh, color)


# ── Main source card ───────────────────────────────────────────────────────────
class SourceCard(QFrame):
    toggle_requested = pyqtSignal(int)

    def __init__(self, source: SourceState, parent=None):
        super().__init__(parent)
        self.src = source
        self._gc = GROUP_COLORS[source.group]
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumWidth(220)
        self.setMaximumWidth(340)
        self._build_ui()
        self.refresh(source)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        # ── Header row ──
        hdr = QHBoxLayout()
        hdr.setSpacing(6)

        self._lbl_name = QLabel()
        self._lbl_name.setFont(QFont("Courier New", 10, QFont.Weight.Bold))

        self._lbl_usb = QLabel()
        self._lbl_usb.setFont(QFont("Courier New", 8))
        self._lbl_usb.setStyleSheet("color:#445566; background:#111122; padding:1px 4px; border-radius:2px;")

        self._badge = SignalBadge()

        self._btn = QPushButton()
        self._btn.setFixedWidth(52)
        self._btn.setFont(QFont("Courier New", 8))
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.clicked.connect(lambda: self.toggle_requested.emit(self.src.id))

        hdr.addWidget(self._lbl_name)
        hdr.addWidget(self._lbl_usb)
        hdr.addStretch()
        hdr.addWidget(self._badge)
        hdr.addWidget(self._btn)
        root.addLayout(hdr)

        # ── Group tag ──
        self._lbl_group = QLabel()
        self._lbl_group.setFont(QFont("Courier New", 7))
        root.addWidget(self._lbl_group)

        # ── Video section ──
        self._lbl_video_title = QLabel("VIDEO")
        self._lbl_video_title.setFont(QFont("Courier New", 7))
        self._lbl_video_title.setStyleSheet("color:#445566; letter-spacing:2px;")
        root.addWidget(self._lbl_video_title)

        vrow = QHBoxLayout()
        self._spark_video = SparkLine("#00d4ff", 26)
        vrow.addWidget(self._spark_video)

        self._lbl_vdrop = QLabel()
        self._lbl_vdrop.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._lbl_vdrop.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._lbl_vdrop.setFixedWidth(36)
        vrow.addWidget(self._lbl_vdrop)
        root.addLayout(vrow)

        self._lbl_vinfo = QLabel()
        self._lbl_vinfo.setFont(QFont("Courier New", 8))
        self._lbl_vinfo.setStyleSheet("color:#8899aa;")
        root.addWidget(self._lbl_vinfo)

        # ── Audio section ──
        self._lbl_audio_title = QLabel("AUDIO")
        self._lbl_audio_title.setFont(QFont("Courier New", 7))
        self._lbl_audio_title.setStyleSheet("color:#445566; letter-spacing:2px;")
        root.addWidget(self._lbl_audio_title)

        arow = QHBoxLayout()
        self._spark_audio = SparkLine("#aa44ff", 20)
        arow.addWidget(self._spark_audio)
        self._vu = VUMeter()
        arow.addWidget(self._vu)
        root.addLayout(arow)

        self._lbl_ainfo = QLabel()
        self._lbl_ainfo.setFont(QFont("Courier New", 8))
        self._lbl_ainfo.setStyleSheet("color:#8899aa;")
        root.addWidget(self._lbl_ainfo)

        # ── Footer ──
        foot = QHBoxLayout()
        self._lbl_uptime = QLabel()
        self._lbl_uptime.setFont(QFont("Courier New", 7))
        self._lbl_uptime.setStyleSheet("color:#334455;")

        self._lbl_frames = QLabel()
        self._lbl_frames.setFont(QFont("Courier New", 7))
        self._lbl_frames.setStyleSheet("color:#334455;")

        foot.addWidget(self._lbl_uptime)
        foot.addStretch()
        foot.addWidget(self._lbl_frames)
        root.addLayout(foot)

        # ── Alert strip ──
        self._lbl_alert = QLabel()
        self._lbl_alert.setFont(QFont("Courier New", 8))
        self._lbl_alert.setWordWrap(True)
        self._lbl_alert.hide()
        root.addWidget(self._lbl_alert)

    # ── Refresh ────────────────────────────────────────────────────────────────
    def refresh(self, source: SourceState):
        self.src = source
        sig  = source.signal
        sigc = SIGNAL_COLOR.get(sig, "#334455")
        gc   = self._gc

        # Border color
        if sig == SIGNAL_LOST:
            bc = "#ff3355"
        elif sig == SIGNAL_DEGRADED:
            bc = "#ffaa00"
        elif source.active:
            bc = gc
        else:
            bc = "#1e1e2e"

        self.setStyleSheet(f"""
            SourceCard {{
                background: #0a0a18;
                border: 1px solid {bc};
                border-radius: 6px;
            }}
        """)

        # Header
        self._lbl_name.setText(source.name)
        self._lbl_name.setStyleSheet(f"color:#ddeeff;")
        self._lbl_usb.setText(source.usb_port)
        self._badge.set_signal(sig)

        grp_c = GROUP_COLORS[source.group]
        self._lbl_group.setText(f"Group {GROUP_NAMES[source.group]}  ·  {source.video.res}")
        self._lbl_group.setStyleSheet(f"color:{grp_c}; font-size:7pt; font-family:'Courier New';")

        # Button
        if source.active:
            self._btn.setText("STOP")
            self._btn.setStyleSheet(f"""
                QPushButton {{ background:#ff335520; border:1px solid #ff335566;
                              color:#ff3355; border-radius:3px; padding:2px 4px; }}
                QPushButton:hover {{ background:#ff335540; }}
            """)
        else:
            self._btn.setText("START")
            self._btn.setStyleSheet(f"""
                QPushButton {{ background:{gc}20; border:1px solid {gc}66;
                              color:{gc}; border-radius:3px; padding:2px 4px; }}
                QPushButton:hover {{ background:{gc}40; }}
            """)

        if source.active:
            vc = "#ff3355" if sig == SIGNAL_LOST else "#00d4ff"
            ac = "#ff3355" if source.audio.clipping else "#aa44ff"

            self._spark_video.update_data(source.bitrate_history, vc)
            self._spark_audio.update_data(source.audio_history,   ac)
            self._vu.set_level(source.audio.level)

            drop_c = "#ffaa00" if source.video.dropped > 0 else "#334455"
            self._lbl_vdrop.setText(str(source.video.dropped))
            self._lbl_vdrop.setStyleSheet(f"color:{drop_c}; font-family:'Courier New'; font-weight:bold;")

            self._lbl_vinfo.setText(
                f"{source.video.fps} fps  ·  {source.video.bitrate} Mbps"
            )
            clip_tag = "  ⚠ CLIP" if source.audio.clipping else ""
            self._lbl_ainfo.setText(
                f"{source.audio.sample_rate//1000} kHz  ·  "
                f"{source.audio.channels}ch{clip_tag}"
            )
            self._lbl_ainfo.setStyleSheet(
                f"color:{'#ff3355' if source.audio.clipping else '#8899aa'};"
            )

            h = source.uptime
            self._lbl_uptime.setText(
                f"⏱ {h//3600:02d}:{(h%3600)//60:02d}:{h%60:02d}"
            )
            self._lbl_frames.setText(f"⬛ {source.video.frames:,}")

            # Alert strip
            if source.alerts:
                last = source.alerts[-1]
                c = "#ff3355" if last.kind == "error" else "#ffaa00"
                self._lbl_alert.setText(f"⚠ {last.message}  [{last.timestamp[-8:]}]")
                self._lbl_alert.setStyleSheet(f"color:{c};")
                self._lbl_alert.show()
            else:
                self._lbl_alert.hide()
        else:
            self._spark_video.update_data([0]*60)
            self._spark_audio.update_data([0]*60)
            self._vu.set_level(0)
            self._lbl_vdrop.setText("—")
            self._lbl_vinfo.setText("—")
            self._lbl_ainfo.setText("—")
            self._lbl_uptime.setText("")
            self._lbl_frames.setText("")
            self._lbl_alert.hide()
