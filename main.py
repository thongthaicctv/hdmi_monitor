"""
HDMI → USB Signal Monitor
Entry point — chạy: python main.py
"""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("HDMI Signal Monitor")
    app.setStyle("Fusion")

    # Dark palette
    from PyQt6.QtGui import QPalette, QColor
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window,          QColor(10, 10, 20))
    palette.setColor(QPalette.ColorRole.WindowText,      QColor(200, 200, 220))
    palette.setColor(QPalette.ColorRole.Base,            QColor(15, 15, 28))
    palette.setColor(QPalette.ColorRole.AlternateBase,   QColor(20, 20, 35))
    palette.setColor(QPalette.ColorRole.ToolTipBase,     QColor(10, 10, 20))
    palette.setColor(QPalette.ColorRole.ToolTipText,     QColor(200, 200, 220))
    palette.setColor(QPalette.ColorRole.Text,            QColor(200, 200, 220))
    palette.setColor(QPalette.ColorRole.Button,          QColor(20, 20, 38))
    palette.setColor(QPalette.ColorRole.ButtonText,      QColor(200, 200, 220))
    palette.setColor(QPalette.ColorRole.Highlight,       QColor(0, 180, 255))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(0, 0, 0))
    app.setPalette(palette)

    win = MainWindow()
    win.show()
    sys.exit(app.exec())
