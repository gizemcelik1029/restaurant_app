import sys
from pathlib import Path

from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QMessageBox, QTableWidget


ICON = Path(__file__).resolve().parent.parent / "assets" / "icons" / "kutahya.ico"

MESSAGE_STYLE = """
    QMessageBox { background: #F8FAFC; }
    QMessageBox QLabel {
        color: #17365D; background: transparent;
        font-size: 15px; padding: 6px; font-weight: normal;
    }
    QMessageBox QPushButton {
        min-width: 78px; padding: 9px 14px;
        background: #17365D; color: white; border-radius: 6px;
        border: 2px solid #17365D; font-size: 14px; font-weight: bold;
    }
    QMessageBox QPushButton:focus { border-color: #32C6BD; }
    QMessageBox QPushButton:hover { background: #08777A; border-color: #08777A; }
    QMessageBox QPushButton:pressed { background: #102743; }
"""


def style_message(box):
    box.setTextFormat(Qt.PlainText)
    box.setStyleSheet(MESSAGE_STYLE)
    labels = {QMessageBox.Ok: "Tamam", QMessageBox.Cancel: "Vazgeç",
              QMessageBox.Yes: "Evet", QMessageBox.No: "Hayır",
              QMessageBox.Close: "Kapat", QMessageBox.Retry: "Tekrar dene"}
    for code, text in labels.items():
        button = box.button(code)
        if button is not None:
            button.setText(text)


class Appearance(QObject):
    def eventFilter(self, widget, event):
        # Tabloları ilk hazırlıkta, bildirimleri düğmeleri oluştuktan sonra düzenle.
        if event.type() == QEvent.Polish and isinstance(widget, QTableWidget):
            header = widget.verticalHeader()
            header.hide()
            header.setMinimumSectionSize(44)
            header.setDefaultSectionSize(44)
            widget.horizontalHeader().setMinimumHeight(40)
        elif event.type() == QEvent.Show and isinstance(widget, QMessageBox):
            style_message(widget)
        return False


def setup_appearance(app):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KutahyaSofrasi.RestaurantApp")
    app.setApplicationName("Kütahya Sofrası")
    app.setWindowIcon(QIcon(str(ICON)))
    app.appearance = Appearance(app)
    app.installEventFilter(app.appearance)
