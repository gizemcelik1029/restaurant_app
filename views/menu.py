from PyQt5.QtCore import Qt, QLocale
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from pymongo.errors import PyMongoError
from database.products import CATEGORIES, ProductService, normalize
from views.dialogs import confirm


class ProductDialog(QDialog):
    def __init__(self, parent, product):
        super().__init__(parent)
        self.setWindowTitle("Ürün düzenle" if product else "Yeni ürün")
        self.setMinimumWidth(370)
        form = QFormLayout(self)
        form.setSpacing(14)
        self.name = QLineEdit()
        self.name.setMaxLength(100)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.price = QDoubleSpinBox()
        self.price.setLocale(QLocale(QLocale.Turkish, QLocale.Turkey))
        self.price.setRange(0, 999999.99)
        self.price.setDecimals(2)
        self.price.setSuffix(" TL")
        if product:
            self.name.setText(product["name"])
            self.category.setCurrentText(product["category"])
            self.price.setValue(product["price_kurus"] / 100)
        form.addRow("Ürün adı", self.name)
        form.addRow("Kategori", self.category)
        form.addRow("Fiyat", self.price)
        self.available = QCheckBox("Satışta")
        self.available.setChecked(product.get("available", True) if product else True)
        form.addRow("Durum", self.available)
        cancel = QPushButton("Vazgeç")
        save = QPushButton("Kaydet")
        save.setDefault(True)
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        form.addRow(cancel, save)


class MenuPanel(QWidget):
    def __init__(self, products, admin, check_access):
        super().__init__()
        self.service = ProductService(products, check_access)
        self.products = []
        self.setStyleSheet("""
            QLineEdit, QComboBox, QDoubleSpinBox {
                background: white; color: #17365D; padding: 8px;
                border: 1px solid #ACBDCC; border-radius: 5px;
            }
            QPushButton {
                background: #17365D; color: white; padding: 10px 14px;
                border-radius: 6px; text-align: center;
            }
            QPushButton:hover {background: #086966;}
            QPushButton#add {background: #08777A;}
            QPushButton#remove {background: #943931;}
            QPushButton:disabled, QPushButton#remove:disabled {
                background: #DFE6EC; color: #506175;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Ürün adı ara")
        self.search.setClearButtonEnabled(True)
        self.filter = QComboBox()
        self.filter.addItems(["Tüm kategoriler", *CATEGORIES])
        refresh = QPushButton("Yenile")
        add = QPushButton("+ Ürün ekle", objectName="add")
        top.addWidget(self.search, 1)
        top.addWidget(self.filter)
        top.addWidget(refresh)
        top.addWidget(add)
        layout.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Ürün adı", "Kategori", "Fiyat", "Durum"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)
        bottom = QHBoxLayout()
        self.status = QLabel()
        self.edit = QPushButton("Düzenle")
        self.remove = QPushButton("Sil", objectName="remove")
        bottom.addWidget(self.status, 1)
        for button in (add, self.edit, self.remove):
            button.setVisible(admin)
        bottom.addWidget(self.edit)
        bottom.addWidget(self.remove)
        layout.addLayout(bottom)

        self.search.textChanged.connect(self.display)
        self.filter.currentIndexChanged.connect(self.display)
        self.table.itemSelectionChanged.connect(self.update_actions)
        refresh.clicked.connect(self.reload)
        add.clicked.connect(lambda: self.open_form(None))
        self.edit.clicked.connect(lambda: self.open_form(self.selected()))
        self.remove.clicked.connect(self.delete_selected)

    def reload(self):
        try:
            self.products = self.service.list_products()
        except PyMongoError:
            self.products = []
            self.display()
            self.status.setText("Menü yüklenemedi. Bağlantıyı kontrol edip yenileyin.")
            return
        self.display()

    def display(self):
        query = normalize(self.search.text())
        self.table.setRowCount(0)
        for product in self.products:
            if query not in normalize(product["name"]):
                continue
            if self.filter.currentIndex() and self.filter.currentText() != product["category"]:
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            item = QTableWidgetItem(product["name"])
            item.setData(Qt.UserRole, product)
            self.table.setItem(row, 0, item)
            self.table.setItem(row, 1, QTableWidgetItem(product["category"]))
            lira, kurus = divmod(product["price_kurus"], 100)
            self.table.setItem(row, 2, QTableWidgetItem(f"{lira},{kurus:02d} TL"))
            status = "Satışta" if product.get("available", True) else "Tükendi"
            self.table.setItem(row, 3, QTableWidgetItem(status))
        count = self.table.rowCount()
        self.status.setText(f"{count} ürün" if count else
                            "Eşleşme bulunamadı." if self.products else "İlk ürününüzü ekleyin.")
        self.update_actions()

    def selected(self):
        items = self.table.selectedItems()
        return self.table.item(items[0].row(), 0).data(Qt.UserRole) if items else None

    def update_actions(self):
        active = self.selected() is not None
        self.edit.setEnabled(active)
        self.remove.setEnabled(active)

    def open_form(self, product):
        dialog = ProductDialog(self, product)
        while dialog.exec_() == QDialog.Accepted:
            try:
                self.service.save(dialog.name.text(), dialog.category.currentText(),
                                  round(dialog.price.value() * 100), product, dialog.available.isChecked())
            except (PermissionError, ValueError) as error:
                QMessageBox.warning(self, "Ürün kaydı", str(error))
                continue
            except PyMongoError:
                QMessageBox.warning(self, "Bağlantı hatası", "Kayıt doğrulanamadı. Listeyi yenileyin.")
                return
            self.search.clear()
            self.filter.setCurrentIndex(0)
            self.reload()
            break

    def delete_selected(self):
        product = self.selected()
        if product and confirm(self, "Ürün sil", f"{product['name']} menüden silinsin mi?"):
            try:
                self.service.delete(product)
            except (PermissionError, ValueError) as error:
                QMessageBox.warning(self, "Ürün sil", str(error))
            except PyMongoError:
                QMessageBox.warning(self, "Bağlantı hatası", "Silme işlemi doğrulanamadı.")
            self.reload()
