from datetime import datetime, timezone

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
from pymongo.errors import PyMongoError

from database.activity import for_day
from database.orders import money
from database.payments import TURKEY
from database.products import normalize
from views.payment import STYLE


def cancel_reason(parent, item, count):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Sipariş iptali")
    dialog.setMinimumWidth(420)
    layout = QVBoxLayout(dialog)
    layout.setSpacing(14)
    title = QLabel()
    title.setTextFormat(Qt.PlainText)
    title.setWordWrap(True)
    title.setText(f"{count} adet {item['name']} • {money(count * item['price_kurus'])}")
    layout.addWidget(title)
    reasons = QComboBox()
    reasons.setStyleSheet("background:white; color:#17365D; padding:7px;")
    reasons.addItems(["İptal nedeni seçin", "Müşteri vazgeçti", "Yanlış sipariş",
                      "Ürün tükendi", "Mutfak kaynaklı sorun", "Diğer"])
    layout.addWidget(reasons)
    detail = QLineEdit()
    detail.setMaxLength(160)
    detail.setPlaceholderText("İptal nedenini yazın")
    layout.addWidget(detail)
    buttons = QHBoxLayout()
    back = QPushButton("Vazgeç")
    confirm = QPushButton("İptali kaydet")
    confirm.setStyleSheet("QPushButton:enabled {background:#A4382C;color:white;}")
    buttons.addWidget(back)
    buttons.addWidget(confirm)
    layout.addLayout(buttons)

    def update():
        other = reasons.currentText() == "Diğer"
        detail.setVisible(other)
        confirm.setEnabled(reasons.currentIndex() > 0 and (not other or bool(detail.text().strip())))

    reasons.currentIndexChanged.connect(update)
    detail.textChanged.connect(update)
    back.clicked.connect(dialog.reject)
    confirm.clicked.connect(dialog.accept)
    update()
    result = ""
    if dialog.exec_() == QDialog.Accepted:
        result = detail.text().strip() if reasons.currentText() == "Diğer" else reasons.currentText()
    dialog.deleteLater()
    return result


class ActivityPanel(QWidget):
    def __init__(self, tables, check_access):
        super().__init__()
        self.tables = tables
        self.check_access = check_access
        self.entries = []
        self.setStyleSheet(STYLE + """
            QLineEdit {background:white; color:#17365D; padding:8px; border:1px solid #CBD5E1;}
            QCheckBox {color:#17365D;}
            QTableWidget::item {padding:4px 7px;}
            QTableWidget {background:white; color:#17365D; alternate-background-color:#F1F6FA;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        title = QLabel("İşlem Geçmişi")
        title.setStyleSheet("font-size:20px; font-weight:bold;")
        layout.addWidget(title)
        row = QHBoxLayout()
        self.date = QDateEdit()
        self.date.setDisplayFormat("dd.MM.yyyy")
        self.date.setLocale(QLocale(QLocale.Turkish))
        self.date.setCalendarPopup(True)
        self.date.setDate(QDate(datetime.now(TURKEY).date()))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Personel, masa veya ürün ara")
        self.search.setClearButtonEnabled(True)
        self.only = QCheckBox("Yalnızca iptaller")
        refresh = QPushButton("Yenile")
        row.addWidget(self.date)
        row.addWidget(self.search, 1)
        row.addWidget(self.only)
        row.addWidget(refresh)
        layout.addLayout(row)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.grid = QTableWidget(0, 6)
        self.grid.setHorizontalHeaderLabels(["Saat", "Masa", "Personel", "İşlem", "Ayrıntı", "Tutar"])
        self.grid.verticalHeader().hide()
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.grid.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.grid.setAlternatingRowColors(True)
        self.grid.setShowGrid(False)
        layout.addWidget(self.grid)
        self.date.dateChanged.connect(self.reload)
        refresh.clicked.connect(self.reload)
        self.search.textChanged.connect(self.render)
        self.only.toggled.connect(self.render)

    def reload(self):
        self.entries = []
        self.grid.setRowCount(0)
        try:
            self.entries = for_day(self.tables, self.check_access, self.date.date().toPyDate())
        except (PermissionError, PyMongoError):
            self.summary.setText("Kayıtlar yüklenemedi. Yetkinizi ve bağlantıyı kontrol edin.")
            return
        self.render()

    def render(self):
        query = normalize(self.search.text())
        self.grid.setRowCount(0)
        units = amount = 0
        for entry in self.entries:
            cancelled = entry["action"] == "Ürün iptali"
            if self.only.isChecked() and not cancelled:
                continue
            detail = []
            if entry.get("product"):
                qty = str(entry["quantity"]) + " × " if "quantity" in entry else ""
                detail.append(qty + entry["product"])
            if entry.get("reason"):
                detail.append("Neden: " + entry["reason"])
            if entry.get("note"):
                detail.append("Not: " + entry["note"])
            if entry.get("target"):
                detail.append(f"Hedef masa {entry['target']}")
            if entry.get("method"):
                detail.append(entry["method"])
            if entry.get("discount"):
                detail.append("İndirim: " + money(entry["discount"]))
            stamp = entry["time"]
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            info = "\n".join(detail) or "—"
            search = f"Masa {entry['table']} {entry['actor']} {entry['action']} {info}"
            if query not in normalize(search):
                continue
            if cancelled:
                units += entry["quantity"]
                amount += entry["amount"]
            row = self.grid.rowCount()
            self.grid.insertRow(row)
            values = [stamp.astimezone(TURKEY).strftime("%H:%M:%S"), str(entry["table"]),
                      entry["actor"], entry["action"], info,
                      money(entry["amount"]) if "amount" in entry else "—"]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.grid.setItem(row, col, cell)
            self.grid.resizeRowToContents(row)
            self.grid.setRowHeight(row, max(42, self.grid.rowHeight(row) + 8))
        self.summary.setText(f"{self.grid.rowCount()} işlem    •    İptal edilen ürün: {units} adet    •    İptal tutarı: {money(amount)}")
