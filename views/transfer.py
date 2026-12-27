from PyQt5.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QMessageBox, QPushButton
from pymongo.errors import PyMongoError
from database.orders import money, total_kurus
from views.dialogs import confirm
from views.payment import STYLE


class TransferDialog(QDialog):
    def __init__(self, parent, tables):
        super().__init__(parent)
        self.source = parent.table
        self.service = parent.parent().transfers
        self.targets = [t for t in tables if t["_id"] != self.source["_id"]]
        self.amount = total_kurus(self.source["items"])
        self.setWindowTitle("Masa işlemleri")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        form.setContentsMargins(22, 22, 22, 22)
        form.setSpacing(15)
        form.addRow("Kaynak", QLabel(f"Masa {self.source['_id']}  •  {money(self.amount)}"))
        self.mode = QComboBox()
        self.mode.addItem("Boş masaya taşı")
        if self.source["items"]:
            self.mode.addItem("Dolu masayla birleştir")
        self.target = QComboBox()
        self.summary = QLabel()
        form.addRow("İşlem", self.mode)
        form.addRow("Hedef masa", self.target)
        form.addRow("İşlem sonrası", self.summary)
        cancel = QPushButton("Vazgeç")
        self.submit = QPushButton()
        form.addRow(cancel, self.submit)
        cancel.clicked.connect(self.reject)
        self.submit.clicked.connect(self.run)
        self.mode.currentIndexChanged.connect(self.reload)
        self.target.currentIndexChanged.connect(self.preview)
        self.reload()

    def reload(self):
        merge = self.mode.currentIndex() == 1
        self.submit.setText("Birleştir" if merge else "Taşı")
        self.target.clear()
        self.options = []
        for table in self.targets:
            if bool(table["session_id"]) == merge:
                state = money(total_kurus(table["items"])) if merge else "Boş"
                self.options.append(table)
                self.target.addItem(f"Masa {table['_id']}  •  {state}")
        self.preview()

    def preview(self):
        index = self.target.currentIndex()
        table = self.options[index] if index >= 0 else None
        self.submit.setEnabled(table is not None)
        if table is None:
            self.summary.setText("Uygun masa yok.")
            return
        amount = self.amount + total_kurus(table["items"])
        self.summary.setText(f"Masa {table['_id']}  •  {money(amount)}")

    def run(self):
        index = self.target.currentIndex()
        table = self.options[index] if index >= 0 else None
        if not table:
            return
        text = (f"Masa {self.source['_id']} boşalacak.\n"
                f"Hedef hesap: {self.summary.text()}\nİşlemi onaylıyor musunuz?")
        if not confirm(self, self.submit.text(), text):
            return
        try:
            self.service.transfer(self.source, table, self.mode.currentIndex() == 1)
        except (ValueError, PermissionError) as error:
            QMessageBox.warning(self, "Masa işlemi", str(error))
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası", "Masaları yenileyip iki masayı kontrol edin.")
        self.accept()
