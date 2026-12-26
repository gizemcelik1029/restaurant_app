from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QMessageBox


def confirm(parent, title, text):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    box.setIcon(QMessageBox.Question)
    box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    box.button(QMessageBox.Yes).setText("Evet")
    box.button(QMessageBox.No).setText("Hayır")
    box.setDefaultButton(QMessageBox.No)
    box.setEscapeButton(QMessageBox.No)
    box.setStyleSheet("""
        QMessageBox { background: #F8FAFC; }
        QLabel { color: #17365D; }
        QPushButton {
            background: #17365D; color: white; border: 2px solid #17365D;
            border-radius: 6px; padding: 8px 12px; min-width: 72px;
            text-align: center;
        }
        QPushButton:focus { border-color: #4BC6BD; }
        QPushButton:hover { background: #086967; }
        QPushButton:pressed { background: #102743; }
    """)
    return box.exec_() == QMessageBox.Yes
