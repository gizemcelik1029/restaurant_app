from views.payment import PaymentDialog
from views.activity import cancel_reason
from views.transfer import TransferDialog
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QDialog, QInputDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)
from pymongo.errors import PyMongoError

from database.orders import OrderService, item_label, money, total_kurus
from database.products import normalize
from views.dialogs import confirm


class OrderDialog(QDialog):
    def __init__(self, parent, table):
        super().__init__(parent)
        self.table = table
        self.tables = parent.service
        db = parent.login_window.database
        self.orders = OrderService(db.tables, db.products, parent.username)
        self.products = list(db.products.find({"available": {"$ne": False}}).sort("name_key", 1))
        self.setWindowTitle(f"Masa {table['_id']} • Sipariş ve adisyon")
        self.resize(940, 530)
        self.setStyleSheet("""
            QDialog {background:#F3F6FA;}
            QLabel {color:#17365D; font-size:15px;}
            QLabel[heading="true"] {font-weight:bold; font-size:20px;}
            QLineEdit, QListWidget, QSpinBox, QTableWidget {
                background:white; color:#17365D; border:1px solid #CBD5E1;
                border-radius:6px; padding:6px;
                selection-background-color:#D5EEEB; selection-color:#17365D;
            }
            QListWidget::item {padding:8px;}
            QPushButton {background:#17365D;color:white;border:0;
                         border-radius:6px;padding:10px 14px;text-align:center;}
            QPushButton:hover {background:#08777A;}
            QPushButton:disabled {background:#DFE6EC;color:#506175;}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        left, right = QVBoxLayout(), QVBoxLayout()
        layout.addLayout(left, 2)
        layout.addLayout(right, 3)
        for column, title in [(left, "Menü"), (right, f"Masa {table['_id']}  •  Adisyon")]:
            column.setSpacing(12)
            heading = QLabel(title)
            heading.setProperty("heading", True)
            column.addWidget(heading)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Ürün ara")
        self.search.setClearButtonEnabled(True)
        self.menu = QListWidget()
        self.quantity = QSpinBox()
        self.quantity.setRange(1, 99)
        self.quantity.setSuffix(" adet")
        self.add = QPushButton("Ekle")
        left.addWidget(self.search)
        left.addWidget(self.menu)
        self.note = QLineEdit()
        self.note.setPlaceholderText("Sipariş notu (isteğe bağlı)")
        self.note.setMaxLength(100)
        self.note.setClearButtonEnabled(True)
        left.addWidget(self.note)
        row = QHBoxLayout()
        row.addWidget(self.quantity, 1)
        row.addWidget(self.add)
        left.addLayout(row)

        self.bill = QTableWidget(0, 4)
        self.bill.setHorizontalHeaderLabels(["Ürün", "Birim fiyat", "Adet", "Tutar"])
        header = self.bill.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        self.bill.verticalHeader().hide()
        self.bill.setSelectionMode(QAbstractItemView.SingleSelection)
        self.bill.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.bill.setEditTriggers(QAbstractItemView.NoEditTriggers)
        right.addWidget(self.bill)
        actions = QHBoxLayout()
        self.controls = []
        for label, delta in [("− 1", -1), ("+ 1", 1), ("Satırı iptal et", 0)]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked, step=delta: self.change(step))
            self.controls.append(button)
            actions.addWidget(button)
        edit_note = QPushButton("Notu düzenle")
        edit_note.clicked.connect(self.edit_note)
        self.controls.append(edit_note)
        actions.addWidget(edit_note)
        right.addLayout(actions)
        self.total = QLabel()
        self.total.setProperty("heading", True)
        right.addWidget(self.total)
        row = QHBoxLayout()
        self.close_table = QPushButton("Boş masayı kapat")
        back = QPushButton("Masalara dön")
        self.pay = QPushButton("Ödeme al")
        self.pay.setStyleSheet("QPushButton:enabled {background:#08777A; color:white;}")
        self.pay.clicked.connect(self.open_payment)
        row.addWidget(self.close_table)
        row.addWidget(self.pay)
        self.move = QPushButton("Masa işlemleri")
        self.move.clicked.connect(self.transfer)
        row.addWidget(self.move)
        row.addWidget(back)
        right.addLayout(row)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.search.textChanged.connect(self.filter_menu)
        self.menu.currentRowChanged.connect(lambda index: self.add.setEnabled(index >= 0))
        self.add.clicked.connect(self.add_item)
        self.bill.itemSelectionChanged.connect(self.update_controls)
        self.close_table.clicked.connect(self.close_empty)
        back.clicked.connect(self.accept)
        self.filter_menu()
        self.render()

    def filter_menu(self):
        query = normalize(self.search.text())
        self.visible_products = [p for p in self.products if query in normalize(p["name"])]
        self.menu.clear()
        for product in self.visible_products:
            self.menu.addItem(f"{product['name']}   ·   {money(product['price_kurus'])}")
        self.add.setEnabled(False)
        if not self.visible_products:
            self.menu.addItem("Eşleşme yok" if self.products else "Satışta ürün bulunmuyor.")
            self.menu.item(0).setFlags(Qt.NoItemFlags)

    def render(self):
        items = self.table["items"]
        self.bill.setRowCount(0)
        for row, item in enumerate(items):
            self.bill.insertRow(row)
            price, qty = item["price_kurus"], item["quantity"]
            for col, value in enumerate([item_label(item), money(price), str(qty), money(price * qty)]):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.bill.setItem(row, col, cell)
            self.bill.resizeRowToContents(row)
            self.bill.setRowHeight(row, max(38, self.bill.rowHeight(row)))
        self.total.setText("Toplam   " + money(total_kurus(items)))
        self.close_table.setEnabled(not items)
        self.close_table.setVisible(not items)
        self.pay.setVisible(bool(items))
        self.update_controls()

    def update_controls(self):
        for button in self.controls:
            button.setEnabled(bool(self.bill.selectedItems()))

    def add_item(self):
        row = self.menu.currentRow()
        if 0 <= row < len(self.visible_products):
            self.apply_change(self.orders.add, self.visible_products[row], self.quantity.value(), self.note.text())
            self.note.clear()
            self.quantity.setValue(1)

    def edit_note(self):
        row = self.bill.currentRow()
        if row < 0:
            return
        item = self.table["items"][row]
        dialog = QInputDialog(self)
        dialog.setWindowTitle("Sipariş notu")
        dialog.setLabelText(f"{item['quantity']} adet • {item['name']} (silmek için boş bırakın)")
        dialog.setTextValue(item.get("note", ""))
        dialog.findChild(QLineEdit).setMaxLength(100)
        dialog.setOkButtonText("Kaydet")
        dialog.setCancelButtonText("Vazgeç")
        if dialog.exec_() == QDialog.Accepted:
            self.apply_change(self.orders.set_note, row, dialog.textValue())
            self.bill.selectRow(row)
        dialog.deleteLater()

    def change(self, delta):
        row = self.bill.currentRow()
        if row < 0:
            return
        item = self.table["items"][row]
        count = item["quantity"] + delta if delta else 0
        reason = ""
        if count < item["quantity"]:
            reason = cancel_reason(self, item, item["quantity"] - count)
            if not reason:
                return
        self.apply_change(self.orders.set_quantity, row, count, reason)
        if count:
            self.bill.selectRow(row)

    def apply_change(self, operation, *args):
        try:
            self.parent().check_access()
            operation(self.table, *args)
            self.render()
        except (PermissionError, ValueError) as error:
            QMessageBox.warning(self, "Sipariş", str(error))
            self.reject()
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası", "Kaydı kontrol etmek için masayı tekrar açın.")
            self.reject()

    def transfer(self):
        try:
            self.parent().check_access()
            targets = self.tables.list_tables()
        except (PermissionError, PyMongoError):
            QMessageBox.warning(self, "Masa işlemi", "Yetkinizi ve bağlantınızı kontrol edin.")
            return
        dialog = TransferDialog(self, targets)
        if dialog.exec_() == QDialog.Accepted:
            self.accept()
        dialog.deleteLater()

    def open_payment(self):
        dashboard = self.parent()
        dialog = PaymentDialog(self, dashboard.payments, dashboard.username)
        if dialog.exec_() == QDialog.Accepted:
            self.accept()
        dialog.deleteLater()

    def close_empty(self):
        if confirm(self, "Masa işlemi", f"Masa {self.table['_id']} kapatılsın mı?"):
            try:
                self.parent().check_access()
                if not self.tables.close_empty_table(self.table["_id"], self.table["session_id"]):
                    QMessageBox.warning(self, "Masa değişti", "Masanın durumunu kontrol edin.")
            except (PermissionError, PyMongoError):
                QMessageBox.warning(self, "Bağlantı hatası", "Masa durumunu yenileyin.")
            self.accept()

