from collections import Counter
from datetime import datetime, timezone

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)
from pymongo.errors import PyMongoError

from database.orders import item_label, money, total_kurus
from database.payments import METHODS, TURKEY, discount_kurus, split_bill
from views.dialogs import confirm
from views.receipt import ReceiptDialog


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
        self.setMinimumWidth(445)
        self.setStyleSheet(STYLE)
        form = QFormLayout(self)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(10)
        self.full_amount = self.total
        self.mode = QComboBox()
        self.mode.addItems(["Tüm adisyon", "Ürün seçerek öde"])
        form.addRow("Ödeme kapsamı", self.mode)
        self.lines = QTableWidget(len(self.table["items"]), 4)
        self.lines.setHorizontalHeaderLabels(["Ürün", "Birim fiyat", "Masada", "Ödenecek adet"])
        self.lines.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.lines.setColumnWidth(1, 120)
        self.lines.setColumnWidth(2, 95)
        self.lines.setColumnWidth(3, 160)
        self.lines.setMinimumWidth(655)
        self.lines.verticalHeader().hide()
        self.lines.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.lines.setFixedHeight(min(205, 62 + 54 * len(self.table["items"])))
        self.spins = []
        for row, item in enumerate(self.table["items"]):
            self.lines.setRowHeight(row, 54)
            for col, value in enumerate([item_label(item), money(item["price_kurus"]), str(item["quantity"])]):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.lines.setItem(row, col, cell)
            spin = QSpinBox()
            spin.setRange(0, item["quantity"])
            self.lines.setCellWidget(row, 3, spin)
            self.spins.append(spin)
            spin.valueChanged.connect(self.update_amount)
        self.lines.hide()
        form.addRow(self.lines)
        self.percent = QSpinBox(self)
        self.percent.setRange(0, 99)
        self.percent.setPrefix("% ")
        self.discount_info = QLabel()
        if parent.parent().admin:
            form.addRow("İndirim oranı", self.percent)
            form.addRow("Ara toplam", self.discount_info)
            self.percent.valueChanged.connect(self.update_amount)
        else:
            self.percent.hide()
        self.amount = QLabel(money(self.total), objectName="amount")
        self.balance = QLabel()
        form.addRow("Tahsil edilecek", self.amount)
        form.addRow("Ödeme sonrası", self.balance)
        self.method = QComboBox()
        self.method.addItems(METHODS)
        self.people = QSpinBox()
        self.people.setRange(1, min(999, self.total))
        self.shares = QLabel()
        form.addRow("Ödeme yöntemi", self.method)
        form.addRow("Kişi sayısı", self.people)
        form.addRow("Kişi başı", self.shares)
        self.people.valueChanged.connect(self.update_shares)
        cancel = QPushButton("Vazgeç")
        self.pay = QPushButton("Ödemeyi kaydet", objectName="collect")
        cancel.clicked.connect(self.reject)
        self.pay.clicked.connect(self.collect)
        form.addRow(cancel, self.pay)
        self.mode.currentIndexChanged.connect(self.switch_mode)
        self.update_amount()

    def switch_mode(self, index):
        self.setMinimumWidth(735 if index else 445)
        self.lines.setVisible(index == 1)
        self.people.setValue(1)
        self.update_amount()
        self.layout().activate()
        self.adjustSize()

    def quantities(self):
        if self.mode.currentIndex() == 0:
            return None
        return [spin.value() for spin in self.spins]

    def update_amount(self):
        counts = self.quantities()
        gross = self.full_amount if counts is None else sum(
            item["price_kurus"] * n for item, n in zip(self.table["items"], counts)
        )
        discount = discount_kurus(gross, self.percent.value())
        self.total = gross - discount
        self.discount_info.setText(f"{money(gross)}  •  İndirim {money(discount)}")
        self.amount.setText(money(self.total))
        # Ödenmeyen ürünlerin fiyatı indirimden etkilenmez.
        left = self.full_amount - gross
        self.balance.setText(f"Masada kalan {money(left)}" if left else "Masa kapanacak")
        self.people.setMaximum(max(1, min(999, self.total)))
        self.pay.setEnabled(self.total > 0)
        self.update_shares()

    def update_shares(self):
        if not self.total:
            self.shares.setText("Ödenecek adedi seçin.")
            return
        shares = split_bill(self.total, self.people.value())
        self.shares.setText("\n".join(
            f"{count} kişi × {money(amount)}" for amount, count in Counter(shares).items()
        ))

    def collect(self):
        method = self.method.currentText()
        text = (f"Masa {self.table['_id']} • {method}\n"
                f"{money(self.total)} tahsil edildi mi?\n{self.balance.text()}")
        if self.percent.value():
            text = f"%{self.percent.value()} indirim • {self.discount_info.text()}\n" + text
        if not confirm(self, "Tahsilat onayı", text):
            return
        try:
            self.service.collect(self.table, method, self.people.value(), self.username,
                                 self.quantities(), self.percent.value())
        except (PermissionError, ValueError) as error:
            QMessageBox.warning(self, "Adisyon", str(error))
        except (PermissionError, PyMongoError):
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
        self.charts = QPushButton("Satış grafikleri")
        self.charts.clicked.connect(self.show_charts)
        row.addWidget(self.charts)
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
        self.history.setSelectionMode(QAbstractItemView.SingleSelection)
        self.history.cellDoubleClicked.connect(self.show_receipt)
        layout.addWidget(self.history)
        footer = QHBoxLayout()
        footer.addWidget(QLabel("Ayrıntılar için bir ödemeye çift tıklayın."))
        footer.addStretch()
        self.details = QPushButton("Ödeme ayrıntıları", objectName="collect")
        self.details.setEnabled(False)
        self.details.clicked.connect(lambda: self.show_receipt(self.history.currentRow()))
        self.history.itemSelectionChanged.connect(
            lambda: self.details.setEnabled(bool(self.history.selectedItems())))
        footer.addWidget(self.details)
        layout.addLayout(footer)
        refresh.clicked.connect(self.reload)
        self.date.dateChanged.connect(self.reload)

    def show_receipt(self, row, column=0):
        if not 0 <= row < self.history.rowCount():
            return
        try:
            self.service.check_access(admin=True)
        except (PermissionError, PyMongoError):
            QMessageBox.warning(self, "Raporlar", "Yetkinizi ve bağlantınızı kontrol edin.")
            return
        dialog = ReceiptDialog(self, self.receipts[row])
        dialog.exec_()
        dialog.deleteLater()

    def show_charts(self):
        from views.charts import SalesCharts
        dialog = SalesCharts(self, self.date.text(), self.receipts)
        dialog.exec_()
        dialog.deleteLater()

    def reload(self):
        self.charts.setEnabled(False)
        self.history.setRowCount(0)
        try:
            receipts = self.service.for_day(self.date.date().toPyDate())
        except (PermissionError, PyMongoError):
            self.summary.setText("Ödemeler yüklenemedi. Bağlantıyı kontrol edip yenileyin.")
            return
        self.receipts = receipts
        self.charts.setEnabled(bool(receipts))
        totals = Counter()
        discounts = sum(r.get("discount_kurus", 0) for r in receipts)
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
                             f"     •     Kart {money(totals['Kart'])}     •     İndirim {money(discounts)}     •     Ciro {money(sum(totals.values()))}")
