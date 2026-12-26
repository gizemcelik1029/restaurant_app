from collections import Counter
from datetime import datetime, timezone

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)
from pymongo.errors import PyMongoError

from database.orders import money, total_kurus
from database.payments import METHODS, TURKEY, split_bill
from views.dialogs import confirm


STYLE = """
    QDialog {background:#F3F6FA;}
    QLabel {color:#17365D;}
    QLabel#amount {color:#086967; font-size:24px; font-weight:bold;}
    QComboBox, QSpinBox, QDateEdit {
        background:white; color:#17365D; padding:7px; border:1px solid #CBD5E1;
    }
    QPushButton {background:#17365D; color:white; padding:10px; border-radius:6px;}
    QPushButton:hover {background:#254D74;}
    QPushButton#collect {background:#08777A;}
    QPushButton#collect:hover {background:#065F62;}
"""


class PaymentDialog(QDialog):
    def __init__(self, parent, payment_service, username):
        super().__init__(parent)
        self.service = payment_service
        self.username = username
        self.table = parent.table
        self.total = total_kurus(self.table["items"])
        self.setWindowTitle(f"Masa {self.table['_id']} • Ödeme")
        self.setMinimumWidth(410)
        self.setStyleSheet(STYLE)
        form = QFormLayout(self)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(16)
        form.addRow("Toplam", QLabel(money(self.total), objectName="amount"))
        self.method = QComboBox()
        self.method.addItems(METHODS)
        self.people = QSpinBox()
        self.people.setRange(1, min(999, self.total))
        self.shares = QLabel()
        form.addRow("Ödeme yöntemi", self.method)
        form.addRow("Kişi sayısı", self.people)
        form.addRow("Kişi başı", self.shares)
        self.people.valueChanged.connect(self.update_shares)
        self.update_shares()
        cancel = QPushButton("Vazgeç")
        self.pay = QPushButton("Ödemeyi kaydet", objectName="collect")
        cancel.clicked.connect(self.reject)
        self.pay.clicked.connect(self.collect)
        form.addRow(cancel, self.pay)

    def update_shares(self):
        shares = split_bill(self.total, self.people.value())
        self.shares.setText("\n".join(
            f"{count} kişi × {money(amount)}" for amount, count in Counter(shares).items()
        ))

    def collect(self):
        method = self.method.currentText()
        text = (f"Masa {self.table['_id']} • {method}\n"
                f"{money(self.total)} tahsil edildi mi?\nOnayladığınızda masa kapanacak.")
        if not confirm(self, "Tahsilat onayı", text):
            return
        try:
            self.service.collect(self.table, method, self.people.value(), self.username)
        except ValueError as error:
            QMessageBox.warning(self, "Adisyon", str(error))
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası",
                                "Kayıt doğrulanamadı. Tekrar tahsilat yapmadan önce "
                                "Raporlar bölümünü yenileyip masayı kontrol edin.")
        # Hata durumunda da eski adisyona dönmek yerine güncel masaları yükle.
        self.accept()


class PaymentHistory(QWidget):
    def __init__(self, service):
        super().__init__()
        self.service = service
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        row = QHBoxLayout()
        row.addWidget(QLabel("Ödeme geçmişi"))
        row.addStretch()
        self.date = QDateEdit()
        self.date.setLocale(QLocale(QLocale.Turkish))
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd.MM.yyyy")
        self.date.setDate(QDate(datetime.now(TURKEY).date()))
        row.addWidget(self.date)
        refresh = QPushButton("Yenile")
        row.addWidget(refresh)
        layout.addLayout(row)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.history = QTableWidget(0, 6)
        self.history.setHorizontalHeaderLabels(["Saat", "Masa", "Yöntem", "Kişi", "Personel", "Tutar"])
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history.verticalHeader().hide()
        self.history.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history.setShowGrid(False)
        layout.addWidget(self.history)
        refresh.clicked.connect(self.reload)
        self.date.dateChanged.connect(self.reload)

    def reload(self):
        self.history.setRowCount(0)
        try:
            receipts = self.service.for_day(self.date.date().toPyDate())
        except PyMongoError:
            self.summary.setText("Ödemeler yüklenemedi. Bağlantıyı kontrol edip yenileyin.")
            return
        totals = Counter()
        for row, receipt in enumerate(receipts):
            totals[receipt["method"]] += receipt["total_kurus"]
            paid_at = receipt["paid_at"]
            if paid_at.tzinfo is None:
                paid_at = paid_at.replace(tzinfo=timezone.utc)
            values = [paid_at.astimezone(TURKEY).strftime("%H:%M"), str(receipt["table_number"]),
                      receipt["method"], str(len(receipt["shares_kurus"])),
                      receipt["cashier"], money(receipt["total_kurus"])]
            self.history.insertRow(row)
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter)
                self.history.setItem(row, col, item)
        self.summary.setText(f"{len(receipts)} ödeme     •     Nakit {money(totals['Nakit'])}"
                             f"     •     Kart {money(totals['Kart'])}     •     Ciro {money(sum(totals.values()))}")
