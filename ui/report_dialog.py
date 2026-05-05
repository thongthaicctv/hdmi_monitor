"""
ui/report_dialog.py
Dialog xuất báo cáo: JSON summary + CSV log + PDF.
"""
import os
import json
from datetime import datetime
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QTextEdit, QFrame,
    QProgressBar, QMessageBox
)
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt, QThread, pyqtSignal

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

from core.signal_engine import SignalEngine, GROUP_NAMES, SIGNAL_COLOR


class PdfWorker(QThread):
    done    = pyqtSignal(str)
    error   = pyqtSignal(str)
    progress = pyqtSignal(int)

    def __init__(self, engine: SignalEngine, path: str):
        super().__init__()
        self._engine = engine
        self._path   = path

    def run(self):
        try:
            self.progress.emit(10)
            self._build_pdf()
            self.progress.emit(100)
            self.done.emit(self._path)
        except Exception as e:
            self.error.emit(str(e))

    def _build_pdf(self):
        doc = SimpleDocTemplate(
            self._path, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm,
            topMargin=2*cm, bottomMargin=2*cm
        )
        styles = getSampleStyleSheet()
        story  = []
        now    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Title
        title_style = ParagraphStyle(
            "title", parent=styles["Title"],
            fontSize=18, spaceAfter=4,
            textColor=colors.HexColor("#00d4ff")
        )
        story.append(Paragraph("HDMI → USB SIGNAL MONITOR", title_style))
        story.append(Paragraph(f"Báo cáo phiên  ·  {now}", styles["Normal"]))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a1a2a")))
        story.append(Spacer(1, 0.4*cm))
        self.progress.emit(25)

        # Summary table
        srcs = self._engine.sources
        active  = sum(1 for s in srcs if s.active)
        lost    = sum(1 for s in srcs if s.signal == "lost")
        total_f = sum(s.video.frames   for s in srcs)
        total_d = sum(s.video.dropped  for s in srcs)
        alerts  = len(self._engine.get_global_alerts())

        summary_data = [
            ["Tổng nguồn", "Đang hoạt động", "Mất tín hiệu",
             "Tổng frame", "Frame drop", "Tổng cảnh báo"],
            [str(len(srcs)), str(active), str(lost),
             f"{total_f:,}", str(total_d), str(alerts)],
        ]
        t = Table(summary_data, colWidths=[2.7*cm]*6)
        t.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#0a0a18")),
            ("TEXTCOLOR",   (0,0), (-1,0), colors.HexColor("#00d4ff")),
            ("FONTNAME",    (0,0), (-1,-1), "Courier"),
            ("FONTSIZE",    (0,0), (-1,-1), 9),
            ("ALIGN",       (0,0), (-1,-1), "CENTER"),
            ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1),
             [colors.HexColor("#0d0d1a"), colors.HexColor("#111120")]),
            ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#1a1a2a")),
            ("TOPPADDING",  (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",(0,0), (-1,-1), 4),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.5*cm))
        self.progress.emit(45)

        # Per-source table
        story.append(Paragraph("Chi tiết từng nguồn", styles["Heading2"]))
        story.append(Spacer(1, 0.2*cm))

        hdr = ["Nguồn", "USB", "Group", "Trạng thái",
               "FPS", "Bitrate", "Frames", "Drop", "Uptime", "Cảnh báo"]
        rows = [hdr]
        for s in srcs:
            h = s.uptime
            rows.append([
                s.name, s.usb_port, f"Grp {GROUP_NAMES[s.group]}",
                s.signal.upper(),
                str(s.video.fps), f"{s.video.bitrate}M",
                f"{s.video.frames:,}", str(s.video.dropped),
                f"{h//3600:02d}:{(h%3600)//60:02d}:{h%60:02d}",
                str(len(s.alerts)),
            ])

        col_w = [1.8, 1.3, 1.3, 1.7, 1.0, 1.4, 1.8, 1.0, 1.7, 1.4]
        t2 = Table(rows, colWidths=[c*cm for c in col_w])
        row_bgs = []
        for i, s in enumerate(srcs):
            sig = s.signal
            bg = (
                colors.HexColor("#200810") if sig == "lost" else
                colors.HexColor("#1a1200") if sig == "degraded" else
                colors.HexColor("#081208") if sig == "good" else
                colors.HexColor("#0d0d1a")
            )
            row_bgs.append(("BACKGROUND", (0, i+1), (-1, i+1), bg))

        t2.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#111130")),
            ("TEXTCOLOR",   (0,0), (-1,0), colors.HexColor("#aabbcc")),
            ("FONTNAME",    (0,0), (-1,-1), "Courier"),
            ("FONTSIZE",    (0,0), (-1,-1), 7.5),
            ("ALIGN",       (0,0), (-1,-1), "CENTER"),
            ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
            ("GRID",        (0,0), (-1,-1), 0.4, colors.HexColor("#1a1a2a")),
            ("TOPPADDING",  (0,0), (-1,-1), 3),
            ("BOTTOMPADDING",(0,0), (-1,-1), 3),
        ] + row_bgs))
        story.append(t2)
        story.append(Spacer(1, 0.5*cm))
        self.progress.emit(70)

        # Recent alerts
        global_alerts = self._engine.get_global_alerts()
        if global_alerts:
            story.append(Paragraph("Lịch sử cảnh báo (50 gần nhất)", styles["Heading2"]))
            story.append(Spacer(1, 0.2*cm))
            ah = [["Thời gian", "Nguồn", "Loại", "Nội dung"]]
            for a in global_alerts[-50:]:
                ah.append([a.timestamp, a.source, a.kind.upper(), a.message])
            ta = Table(ah, colWidths=[3.5*cm, 2.2*cm, 1.5*cm, 9.3*cm])
            ta.setStyle(TableStyle([
                ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#111130")),
                ("TEXTCOLOR",   (0,0), (-1,0), colors.HexColor("#aabbcc")),
                ("FONTNAME",    (0,0), (-1,-1), "Courier"),
                ("FONTSIZE",    (0,0), (-1,-1), 7),
                ("ALIGN",       (0,0), (-1,-1), "LEFT"),
                ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0,1), (-1,-1),
                 [colors.HexColor("#0d0d1a"), colors.HexColor("#111120")]),
                ("GRID",        (0,0), (-1,-1), 0.3, colors.HexColor("#1a1a2a")),
                ("TOPPADDING",  (0,0), (-1,-1), 2),
                ("BOTTOMPADDING",(0,0), (-1,-1), 2),
            ]))
            story.append(ta)

        self.progress.emit(90)
        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph(
            f"Log file: {self._engine._log_path}", styles["Normal"]
        ))
        doc.build(story)


class ReportDialog(QDialog):
    def __init__(self, engine: SignalEngine, parent=None):
        super().__init__(parent)
        self._engine = engine
        self.setWindowTitle("Xuất báo cáo")
        self.setMinimumSize(540, 400)
        self.setStyleSheet("""
            QDialog { background:#08080f; color:#c0c0d8; }
            QLabel  { color:#c0c0d8; }
        """)
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        title = QLabel("XUẤT BÁO CÁO PHIÊN")
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet("color:#00d4ff; letter-spacing:3px;")
        lay.addWidget(title)

        # Preview area
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setFont(QFont("Courier New", 8))
        self._preview.setStyleSheet("""
            QTextEdit { background:#0a0a18; color:#8899aa;
                        border:1px solid #1a1a2a; border-radius:4px; }
        """)
        lay.addWidget(self._preview)
        self._refresh_preview()

        # Progress
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        self._progress.setStyleSheet("""
            QProgressBar { background:#0a0a18; border:1px solid #1a1a2a;
                           border-radius:3px; height:12px; }
            QProgressBar::chunk { background:#00d4ff; border-radius:3px; }
        """)
        lay.addWidget(self._progress)

        # Buttons
        btn_row = QHBoxLayout()

        btn_json = QPushButton("📄  Xuất JSON")
        btn_json.setFont(QFont("Courier New", 9))
        btn_json.setStyleSheet(self._btn_style("#00d4ff"))
        btn_json.clicked.connect(self._export_json)

        btn_csv = QPushButton("📊  Mở CSV Log")
        btn_csv.setFont(QFont("Courier New", 9))
        btn_csv.setStyleSheet(self._btn_style("#00ff88"))
        btn_csv.clicked.connect(self._open_csv)

        btn_pdf = QPushButton("📑  Xuất PDF")
        btn_pdf.setFont(QFont("Courier New", 9))
        btn_pdf.setStyleSheet(self._btn_style("#aa44ff"))
        btn_pdf.clicked.connect(self._export_pdf)
        if not HAS_REPORTLAB:
            btn_pdf.setEnabled(False)
            btn_pdf.setToolTip("pip install reportlab")

        btn_close = QPushButton("Đóng")
        btn_close.setFont(QFont("Courier New", 9))
        btn_close.setStyleSheet(self._btn_style("#445566"))
        btn_close.clicked.connect(self.close)

        btn_row.addWidget(btn_json)
        btn_row.addWidget(btn_csv)
        btn_row.addWidget(btn_pdf)
        btn_row.addStretch()
        btn_row.addWidget(btn_close)
        lay.addLayout(btn_row)

    def _btn_style(self, c):
        return f"""
            QPushButton {{ background:{c}18; border:1px solid {c}55;
                           color:{c}; border-radius:4px; padding:5px 14px; }}
            QPushButton:hover {{ background:{c}35; }}
            QPushButton:disabled {{ color:#334455; border-color:#1a1a2a; background:#0a0a18; }}
        """

    def _refresh_preview(self):
        srcs    = self._engine.sources
        active  = sum(1 for s in srcs if s.active)
        lost    = sum(1 for s in srcs if s.signal == "lost")
        weak    = sum(1 for s in srcs if s.signal == "degraded")
        frames  = sum(s.video.frames  for s in srcs)
        dropped = sum(s.video.dropped for s in srcs)
        alerts  = self._engine.get_global_alerts()

        lines = [
            f"Thời gian     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Log file      : {self._engine._log_path}",
            "─" * 52,
            f"Tổng nguồn    : {len(srcs)}",
            f"Đang hoạt động: {active}",
            f"Mất tín hiệu  : {lost}",
            f"Tín hiệu yếu  : {weak}",
            f"Tổng frame    : {frames:,}",
            f"Frame dropped : {dropped}",
            f"Tổng cảnh báo : {len(alerts)}",
            "─" * 52,
        ]
        for s in srcs:
            h = s.uptime
            status = "●" if s.signal == "good" else "◐" if s.signal == "degraded" else "✕" if s.signal == "lost" else "○"
            lines.append(
                f"{status} {s.name}  {s.usb_port:<6} "
                f"{s.signal.upper():<10} "
                f"fps={s.video.fps:<3} "
                f"{h//3600:02d}:{(h%3600)//60:02d}:{h%60:02d}"
            )
        self._preview.setPlainText("\n".join(lines))

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu báo cáo JSON", f"report_{datetime.now():%Y%m%d_%H%M%S}.json",
            "JSON files (*.json)"
        )
        if path:
            self._engine.export_report(path)
            QMessageBox.information(self, "Thành công", f"Đã lưu:\n{path}")

    def _open_csv(self):
        import subprocess, sys
        p = self._engine._log_path
        if sys.platform == "win32":
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.call(["open", p])
        else:
            subprocess.call(["xdg-open", p])

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu báo cáo PDF",
            f"report_{datetime.now():%Y%m%d_%H%M%S}.pdf",
            "PDF files (*.pdf)"
        )
        if not path:
            return
        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._worker = PdfWorker(self._engine, path)
        self._worker.progress.connect(self._progress.setValue)
        self._worker.done.connect(self._on_pdf_done)
        self._worker.error.connect(lambda e: QMessageBox.critical(self, "Lỗi", e))
        self._worker.start()

    def _on_pdf_done(self, path):
        self._progress.setVisible(False)
        QMessageBox.information(self, "Thành công", f"Đã xuất PDF:\n{path}")
