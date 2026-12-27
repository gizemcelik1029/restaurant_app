from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout, QHeaderView,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)
from pymongo.errors import PyMongoError
from database.users import ROLES
from views.dialogs import confirm
from views.payment import STYLE


class StaffPanel(QWidget):
    def __init__(self, service, account):
        super().__init__()
        self.service = service
        self.account = account
        self.records = []
        self.setStyleSheet(STYLE + """
            QLineEdit {background:white; color:#17365D; padding:8px; border:1px solid #CBD5E1;}
            QPushButton:disabled {background:#DFE6EC; color:#526678;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(16)
        top = QHBoxLayout()
        top.addWidget(QLabel("Personel yönetimi", objectName="titleStaff"), 1)
        refresh = QPushButton("Yenile")
        add = QPushButton("+ Personel ekle")
        top.addWidget(refresh)
        top.addWidget(add)
        layout.addLayout(top)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Kullanıcı adı", "Yetki", "Durum"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        layout.addWidget(self.table)
        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("İlk yönetici ve oturum açan kullanıcının hesabı korumalıdır."), 1)
        self.edit = QPushButton("Düzenle")
        bottom.addWidget(self.edit)
        layout.addLayout(bottom)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        refresh.clicked.connect(self.reload)
        add.clicked.connect(lambda: self.form(None))
        self.edit.clicked.connect(lambda: self.form(self.records[self.table.currentRow()]))
        self.update_buttons()

    def update_buttons(self):
        row = self.table.currentRow()
        record = self.records[row] if 0 <= row < len(self.records) else None
        self.edit.setEnabled(bool(record and not record.get("owner")
                                  and record["_id"] != self.account["_id"]))

    def reload(self):
        self.table.setRowCount(0)
        try:
            self.records = self.service.staff(self.account)
        except (PyMongoError, PermissionError):
            QMessageBox.warning(self, "Personel", "Bağlantınızı ve yönetici yetkinizi kontrol edin.")
            return
        for row, record in enumerate(self.records):
            self.table.insertRow(row)
            role = ROLES[record.get("role", "waiter")]
            state = "Aktif" if record.get("active", True) else "Pasif"
            for col, text in enumerate([record["username"], role, state]):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.update_buttons()

    def form(self, record):
        dialog = QDialog(self)
        dialog.setWindowTitle("Personeli düzenle" if record else "Personel ekle")
        dialog.setMinimumWidth(410)
        form = QFormLayout(dialog)
        form.setSpacing(14)
        name = QLineEdit()
        password = QLineEdit()
        password.setEchoMode(QLineEdit.Password)
        role = QComboBox()
        for code, label in ROLES.items():
            role.addItem(label, code)
        active = QCheckBox("Hesap aktif")
        active.setChecked(True)
        if record:
            name.setText(record["username"])
            password.setPlaceholderText("Boş bırakırsanız şifre korunur")
            role.setCurrentIndex(role.findData(record.get("role", "waiter")))
            active.setChecked(record.get("active", True))
        form.addRow("Kullanıcı adı", name)
        form.addRow("Şifre", password)
        form.addRow("Yetki", role)
        form.addRow("", active)
        cancel, save = QPushButton("Vazgeç"), QPushButton("Kaydet")
        cancel.clicked.connect(dialog.reject)
        save.clicked.connect(dialog.accept)
        form.addRow(cancel, save)
        while dialog.exec_() == QDialog.Accepted:
            if record and record.get("active", True) and not active.isChecked():
                if not confirm(self, "Personel", "Hesap pasifleştirilsin mi?"):
                    continue
            try:
                self.service.save(self.account, name.text(), password.text(),
                                  role.currentData(), active.isChecked(), record)
            except ValueError as error:
                QMessageBox.warning(self, "Personel", str(error))
                continue
            except (PermissionError, PyMongoError):
                QMessageBox.warning(self, "Personel", "Kayıt doğrulanamadı. Yetkinizi ve bağlantıyı kontrol edin.")
            self.reload()
            break
        password.clear()
        dialog.deleteLater()
