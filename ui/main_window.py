"""
ui/main_window.py
Cửa sổ chính — toolbar, grid 16 card, alert panel, status bar.
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QScrollArea, QLabel, QPushButton, QFrame,
    QSplitter, QStatusBar, QMessageBox, QToolBar,
    QSizePolicy, QComboBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QAction, QIcon

from core.signal_engine import (
    SignalEngine, AlertEntry,
    SIGNAL_GOOD, SIGNAL_DEGRADED, SIGNAL_LOST, SIGNAL_NONE,
    GROUP_NAMES
)
from ui.source_card import SourceCard
from ui.alert_panel import AlertPanel
from ui.report_dialog import ReportDialog

GROUP_COLORS = ["#00d4ff", "#aa44ff", "#00ff88", "#ffaa00"]
NUM_SOURCES  = 16
COLS_OPTIONS = [2, 4, 8]


class StatsBar(QFrame):
    """Thanh thống kê ở trên đầu."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            StatsBar {
                background: #08080f;
                border-bottom: 1px solid #141420;
            }
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(0)

        # Title
        title = QLabel("HDMI → USB  ·  16-CH SIGNAL MONITOR")
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet("color:#e0e0f8; letter-spacing:2px;")
        lay.addWidget(title)
        lay.addStretch()

        # Stat counters
        self._counters: dict[str, QLabel] = {}
        for key, label, color in [
            ("active",  "ACTIVE",  "#00ff88"),
            ("live",    "LIVE",    "#00ff88"),
            ("weak",    "WEAK",    "#ffaa00"),
            ("lost",    "LOST",    "#ff3355"),
            ("frames",  "FRAMES",  "#556677"),
            ("alerts",  "ALERTS",  "#ff335577"),
        ]:
            box = QFrame()
            box.setFixedWidth(80)
            bl  = QVBoxLayout(box)
            bl.setContentsMargins(8, 0, 8, 0)
            bl.setSpacing(1)

            lbl_key = QLabel(label)
            lbl_key.setFont(QFont("Courier New", 7))
            lbl_key.setStyleSheet(f"color:#334455; letter-spacing:2px;")
            lbl_key.setAlignment(Qt.AlignmentFlag.AlignCenter)

            lbl_val = QLabel("0")
            lbl_val.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
            lbl_val.setStyleSheet(f"color:{color};")
            lbl_val.setAlignment(Qt.AlignmentFlag.AlignCenter)

            bl.addWidget(lbl_key)
            bl.addWidget(lbl_val)
            lay.addWidget(box)
            self._counters[key] = lbl_val

    def update_stats(self, engine: SignalEngine):
        srcs = engine.sources
        active = sum(1 for s in srcs if s.active)
        live   = sum(1 for s in srcs if s.signal == SIGNAL_GOOD)
        weak   = sum(1 for s in srcs if s.signal == SIGNAL_DEGRADED)
        lost   = sum(1 for s in srcs if s.signal == SIGNAL_LOST)
        frames = sum(s.video.frames for s in srcs)
        alerts = len(engine.get_global_alerts())

        self._counters["active"].setText(f"{active}/16")
        self._counters["live"].setText(str(live))
        self._counters["weak"].setText(str(weak))
        self._counters["weak"].setStyleSheet(f"color:{'#ffaa00' if weak else '#334455'};")
        self._counters["lost"].setText(str(lost))
        self._counters["lost"].setStyleSheet(f"color:{'#ff3355' if lost else '#334455'};")
        self._counters["frames"].setText(f"{frames:,}" if frames < 1_000_000 else f"{frames//1000}K")
        self._counters["alerts"].setText(str(alerts))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HDMI → USB Signal Monitor  v3.0")
        self.resize(1440, 860)
        self.setMinimumSize(900, 600)

        self._engine = SignalEngine(NUM_SOURCES)
        self._cards:  dict[int, SourceCard] = {}
        self._cols    = 4
        self._filter  = "all"   # all | active | lost | degraded

        self._build_ui()
        self._connect_signals()
        self._engine.start()

        # Refresh stats every second
        self._stat_timer = QTimer(self)
        self._stat_timer.setInterval(1000)
        self._stat_timer.timeout.connect(self._refresh_stats)
        self._stat_timer.start()

    # ── Build UI ───────────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Stats bar
        self._stats_bar = StatsBar()
        root.addWidget(self._stats_bar)

        # Toolbar
        root.addWidget(self._make_toolbar())

        # Main splitter: card grid | alert panel
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background:#141420; width:2px; }")

        # ── Left: scrollable card grid ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background:#070710;")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self._grid_widget = QWidget()
        self._grid_widget.setStyleSheet("background:#070710;")
        self._grid_layout = None
        scroll.setWidget(self._grid_widget)

        # ── Right: alert panel ──
        self._alert_panel = AlertPanel()
        self._alert_panel.setMinimumWidth(300)
        self._alert_panel.setMaximumWidth(420)

        splitter.addWidget(scroll)
        splitter.addWidget(self._alert_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

        # Status bar
        self._status = QStatusBar()
        self._status.setFont(QFont("Courier New", 8))
        self._status.setStyleSheet("""
            QStatusBar { background:#08080f; color:#334455;
                         border-top:1px solid #141420; }
        """)
        self.setStatusBar(self._status)
        self._status.showMessage("● Monitoring active  ·  Log: " + self._engine._log_path)

        self._build_card_grid()

    def _make_toolbar(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(42)
        bar.setStyleSheet("background:#09091a; border-bottom:1px solid #141420;")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 4, 12, 4)
        lay.setSpacing(8)

        # Group buttons
        for gi, lbl in enumerate(["Group A", "Group B", "Group C", "Group D"]):
            gc  = GROUP_COLORS[gi]
            btn = QPushButton(lbl)
            btn.setFont(QFont("Courier New", 8))
            btn.setFixedHeight(28)
            btn.setStyleSheet(f"""
                QPushButton {{ background:{gc}18; border:1px solid {gc}44;
                               color:{gc}; border-radius:3px; padding:2px 10px; }}
                QPushButton:hover {{ background:{gc}35; }}
            """)
            btn.clicked.connect(lambda _, g=gi: self._engine.toggle_group(g))
            lay.addWidget(btn)

        lay.addWidget(self._make_sep())

        # Filter
        lbl_f = QLabel("Lọc:")
        lbl_f.setFont(QFont("Courier New", 8))
        lbl_f.setStyleSheet("color:#445566;")
        lay.addWidget(lbl_f)

        self._filter_combo = QComboBox()
        self._filter_combo.addItems(["Tất cả", "Đang hoạt động", "Mất tín hiệu", "Tín hiệu yếu"])
        self._filter_combo.setFont(QFont("Courier New", 8))
        self._filter_combo.setFixedWidth(140)
        self._filter_combo.setStyleSheet("""
            QComboBox { background:#0d0d1a; border:1px solid #1e1e2e;
                        color:#aabbcc; border-radius:3px; padding:2px 6px; }
            QComboBox::drop-down { border:none; }
            QComboBox QAbstractItemView { background:#0d0d1a; color:#aabbcc;
                                          selection-background-color:#1e1e3a; }
        """)
        self._filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        lay.addWidget(self._filter_combo)

        lay.addWidget(self._make_sep())

        # Columns
        lbl_c = QLabel("Cột:")
        lbl_c.setFont(QFont("Courier New", 8))
        lbl_c.setStyleSheet("color:#445566;")
        lay.addWidget(lbl_c)

        for c in COLS_OPTIONS:
            btn = QPushButton(str(c))
            btn.setFont(QFont("Courier New", 8))
            btn.setFixedSize(30, 26)
            btn.setStyleSheet("""
                QPushButton { background:#0d0d1a; border:1px solid #1e1e2e;
                               color:#778899; border-radius:3px; }
                QPushButton:hover { background:#1a1a2e; color:#aabbcc; }
                QPushButton:checked { background:#1e1e3a; color:#00d4ff;
                                      border-color:#00d4ff66; }
            """)
            btn.setCheckable(True)
            btn.setChecked(c == self._cols)
            btn.clicked.connect(lambda _, cols=c, b=btn: self._set_cols(cols, b))
            lay.addWidget(btn)
            setattr(self, f"_btn_col_{c}", btn)

        lay.addStretch()

        # All ON / All OFF
        btn_on = QPushButton("▶  All ON")
        btn_on.setFont(QFont("Courier New", 8))
        btn_on.setFixedHeight(28)
        btn_on.setStyleSheet("""
            QPushButton { background:#00ff8818; border:1px solid #00ff8844;
                           color:#00ff88; border-radius:3px; padding:2px 12px; }
            QPushButton:hover { background:#00ff8830; }
        """)
        btn_on.clicked.connect(self._all_on)

        btn_off = QPushButton("■  All OFF")
        btn_off.setFont(QFont("Courier New", 8))
        btn_off.setFixedHeight(28)
        btn_off.setStyleSheet("""
            QPushButton { background:#ff335518; border:1px solid #ff335544;
                           color:#ff3355; border-radius:3px; padding:2px 12px; }
            QPushButton:hover { background:#ff335530; }
        """)
        btn_off.clicked.connect(self._all_off)

        btn_report = QPushButton("📑  Báo cáo")
        btn_report.setFont(QFont("Courier New", 8))
        btn_report.setFixedHeight(28)
        btn_report.setStyleSheet("""
            QPushButton { background:#aa44ff18; border:1px solid #aa44ff44;
                           color:#aa44ff; border-radius:3px; padding:2px 12px; }
            QPushButton:hover { background:#aa44ff30; }
        """)
        btn_report.clicked.connect(self._open_report)

        lay.addWidget(btn_on)
        lay.addWidget(btn_off)
        lay.addWidget(self._make_sep())
        lay.addWidget(btn_report)

        return bar

    def _make_sep(self):
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color:#1a1a2a;")
        sep.setFixedWidth(1)
        return sep

    # ── Card grid ──────────────────────────────────────────────────────────────
    def _build_card_grid(self):
        # Clear old layout
        if self._grid_layout:
            while self._grid_layout.count():
                item = self._grid_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)

        from PyQt6.QtWidgets import QGridLayout
        layout = QGridLayout(self._grid_widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        self._grid_layout = layout

        visible = self._visible_sources()
        for idx, src in enumerate(visible):
            row = idx // self._cols
            col = idx %  self._cols
            if src.id not in self._cards:
                card = SourceCard(src, self)
                card.toggle_requested.connect(self._engine.toggle_source)
                self._cards[src.id] = card
            layout.addWidget(self._cards[src.id], row, col)
            self._cards[src.id].setVisible(True)

        # Hide cards not in filter
        shown_ids = {s.id for s in visible}
        for sid, card in self._cards.items():
            card.setVisible(sid in shown_ids)

    def _visible_sources(self):
        srcs = self._engine.sources
        if self._filter == "active":   return [s for s in srcs if s.active]
        if self._filter == "lost":     return [s for s in srcs if s.signal == SIGNAL_LOST]
        if self._filter == "degraded": return [s for s in srcs if s.signal == SIGNAL_DEGRADED]
        return srcs

    # ── Signal connections ────────────────────────────────────────────────────
    def _connect_signals(self):
        self._engine.source_updated.connect(self._on_source_updated)
        self._engine.alert_fired.connect(self._on_alert_fired)

    def _on_source_updated(self, sid: int):
        if sid in self._cards:
            self._cards[sid].refresh(self._engine.sources[sid])

    def _on_alert_fired(self, src_name: str, kind: str, msg: str):
        from datetime import datetime
        entry = AlertEntry(
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            src_name, kind, msg
        )
        self._alert_panel.add_alert(entry)
        # Flash status bar on error
        if kind == "error":
            self._status.setStyleSheet("""
                QStatusBar { background:#200810; color:#ff3355;
                             border-top:1px solid #ff335544; }
            """)
            QTimer.singleShot(2000, self._reset_status_style)

    def _reset_status_style(self):
        self._status.setStyleSheet("""
            QStatusBar { background:#08080f; color:#334455;
                         border-top:1px solid #141420; }
        """)

    # ── Controls ──────────────────────────────────────────────────────────────
    def _set_cols(self, cols: int, btn: QPushButton):
        self._cols = cols
        for c in COLS_OPTIONS:
            getattr(self, f"_btn_col_{c}").setChecked(c == cols)
        self._build_card_grid()

    def _on_filter_changed(self, idx: int):
        mapping = ["all", "active", "lost", "degraded"]
        self._filter = mapping[idx]
        self._build_card_grid()

    def _all_on(self):
        for s in self._engine.sources:
            if not s.active:
                self._engine.toggle_source(s.id)

    def _all_off(self):
        for s in self._engine.sources:
            if s.active:
                self._engine.toggle_source(s.id)

    def _open_report(self):
        dlg = ReportDialog(self._engine, self)
        dlg.exec()

    def _refresh_stats(self):
        self._stats_bar.update_stats(self._engine)

    def closeEvent(self, event):
        self._engine.stop()
        event.accept()
