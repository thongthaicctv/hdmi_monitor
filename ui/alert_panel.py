"""
ui/alert_panel.py
Panel hiển thị log cảnh báo toàn cục.
"""
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QWidget
)
from PyQt6.QtGui import QFont, QColor
from PyQt6.QtCore import Qt, pyqtSignal
from core.signal_engine import AlertEntry


KIND_COLOR = {
    "error": "#ff3355",
    "warn":  "#ffaa00",
    "info":  "#00d4ff",
}
KIND_ICON = {
    "error": "✕",
    "warn":  "⚠",
    "info":  "✓",
}


class AlertRow(QFrame):
    def __init__(self, entry: AlertEntry, parent=None):
        super().__init__(parent)
        c = KIND_COLOR.get(entry.kind, "#8899aa")
        self.setStyleSheet(f"""
            AlertRow {{
                background: {c}11;
                border-left: 2px solid {c};
                border-radius: 2px;
            }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setSpacing(8)

        icon = QLabel(KIND_ICON.get(entry.kind, "·"))
        icon.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        icon.setStyleSheet(f"color:{c};")
        icon.setFixedWidth(12)

        time_lbl = QLabel(entry.timestamp[-8:])
        time_lbl.setFont(QFont("Courier New", 8))
        time_lbl.setStyleSheet("color:#445566;")
        time_lbl.setFixedWidth(56)

        src_lbl = QLabel(entry.source)
        src_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        src_lbl.setStyleSheet(f"color:{c};")
        src_lbl.setFixedWidth(80)

        msg_lbl = QLabel(entry.message)
        msg_lbl.setFont(QFont("Courier New", 8))
        msg_lbl.setStyleSheet("color:#99aabb;")

        lay.addWidget(icon)
        lay.addWidget(time_lbl)
        lay.addWidget(src_lbl)
        lay.addWidget(msg_lbl)
        lay.addStretch()


class AlertPanel(QFrame):
    cleared = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("""
            AlertPanel {
                background: #08080f;
                border: 1px solid #1a1a2a;
                border-radius: 6px;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("◉  ALERT LOG")
        title.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        title.setStyleSheet("color:#ff3355; letter-spacing:3px;")

        self._count_lbl = QLabel("0")
        self._count_lbl.setFont(QFont("Courier New", 9))
        self._count_lbl.setStyleSheet("color:#ff335599;")

        btn_clear = QPushButton("ACK ALL")
        btn_clear.setFont(QFont("Courier New", 8))
        btn_clear.setFixedWidth(70)
        btn_clear.setStyleSheet("""
            QPushButton { background:#ff335518; border:1px solid #ff335544;
                          color:#ff3355; border-radius:3px; padding:2px 6px; }
            QPushButton:hover { background:#ff335535; }
        """)
        btn_clear.clicked.connect(self._clear_all)

        hdr.addWidget(title)
        hdr.addWidget(self._count_lbl)
        hdr.addStretch()
        hdr.addWidget(btn_clear)
        root.addLayout(hdr)

        # Scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("background:transparent;")

        self._inner = QWidget()
        self._inner.setStyleSheet("background:transparent;")
        self._inner_layout = QVBoxLayout(self._inner)
        self._inner_layout.setContentsMargins(0, 0, 0, 0)
        self._inner_layout.setSpacing(2)
        self._inner_layout.addStretch()

        self._scroll.setWidget(self._inner)
        root.addWidget(self._scroll)

        self._rows: list[AlertRow] = []

    def add_alert(self, entry: AlertEntry):
        row = AlertRow(entry)
        # Insert before the stretch
        self._inner_layout.insertWidget(
            self._inner_layout.count() - 1, row
        )
        self._rows.append(row)
        if len(self._rows) > 200:
            old = self._rows.pop(0)
            self._inner_layout.removeWidget(old)
            old.deleteLater()
        self._count_lbl.setText(str(len(self._rows)))
        # Scroll to bottom
        sb = self._scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _clear_all(self):
        for r in self._rows:
            self._inner_layout.removeWidget(r)
            r.deleteLater()
        self._rows.clear()
        self._count_lbl.setText("0")
        self.cleared.emit()
