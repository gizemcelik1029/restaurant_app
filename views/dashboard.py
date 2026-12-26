from pathlib import Path

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import QHeaderView, QMainWindow
from PyQt5.QtWidgets import QGridLayout, QMessageBox, QPushButton, QSizePolicy
from pymongo.errors import PyMongoError
from database.tables import TableService
from views.dialogs import confirm
from views.menu import MenuPanel
from PyQt5.uic import loadUi


BASE_DIR = Path(__file__).resolve().parent.parent


class DashboardWindow(QMainWindow):
    def __init__(self, login_window, username):
        super().__init__()
        loadUi(str(BASE_DIR / "ui" / "dashboard.ui"), self)
        self.login_window = login_window
        self.setAttribute(Qt.WA_DeleteOnClose)

        self.lblWelcome.setTextFormat(Qt.PlainText)
        self.lblWelcome.setText(f"Hoş geldiniz, {username}")
        locale = QLocale(QLocale.Turkish, QLocale.Turkey)
        self.lblDate.setText(locale.toString(QDate.currentDate(), "d MMMM yyyy, dddd"))
        self.tblOrders.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        # Her düğmeyi Designer'daki ilgili sayfayla eşleştir.
        self.pages = {
            self.btnHome: self.pageHome,
            self.btnTables: self.pageTables,
            self.btnMenu: self.pageMenu,
            self.btnReports: self.pageReports,
        }
        for button in self.pages:
            button.clicked.connect(self.change_page)
        self.btnLogout.clicked.connect(self.logout)

        self.setup_tables()
        self.infoMenu.hide()
        self.menuLayout.takeAt(self.menuLayout.count() - 1)
        self.menu = MenuPanel(self.login_window.database.products)
        self.menuLayout.addWidget(self.menu)

    def setup_tables(self):
        self.service = TableService(self.login_window.database.tables)
        self.tables_ready = False
        self.table_data = {}
        self.table_buttons = {}
        self.infoTables.setText("Bir masayı açmak veya boş adisyonu kapatmak için seçin.")
        self.tablesLayout.takeAt(self.tablesLayout.count() - 1)  # Designer'daki boşluk
        grid = QGridLayout()
        grid.setSpacing(14)
        self.tablesLayout.addLayout(grid, 1)
        for number in self.service.numbers:
            button = QPushButton(f"Masa {number}")
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            button.clicked.connect(lambda checked, n=number: self.select_table(n))
            row, column = divmod(number - 1, 4)
            grid.addWidget(button, row, column)
            self.table_buttons[number] = button

        refresh = QPushButton("Masaları yenile")
        refresh.setStyleSheet("background: #17365D; color: white; text-align: center;")
        refresh.clicked.connect(self.refresh_tables)
        self.tablesLayout.addWidget(refresh)
        self.lblHint.setText("Sipariş listesi, ürün ekleme aşamasında bağlanacak.")
        self.refresh_tables()

    def refresh_tables(self):
        try:
            if not self.tables_ready:
                self.service.initialize()
                self.tables_ready = True
            data = self.service.list_tables()
        except PyMongoError:
            data = []

        if len(data) != len(self.table_buttons):
            self.tables_ready = False
            self.valueBusy.setText("—")
            self.valueFree.setText("—")
            self.infoTables.setText("Masalar yüklenemedi. MongoDB bağlantısını kontrol edip yenileyin.")
            for number, button in self.table_buttons.items():
                button.setEnabled(False)
                button.setText(f"Masa {number}\nVeri yok")
                button.setStyleSheet("background: #E1E7ED; color: #344C61; text-align: center;")
            return

        self.table_data = {table["_id"]: table for table in data}
        busy = 0
        for number, table in self.table_data.items():
            occupied = table["session_id"] is not None
            if occupied:
                busy += 1
                status, bg, ink = "Dolu", "#FCE9E6", "#9E342C"
            else:
                status, bg, ink = "Boş", "#E1F5EF", "#096753"
            button = self.table_buttons[number]
            button.setEnabled(True)
            button.setText(f"Masa {number}\n{status}")
            button.setStyleSheet(
                f"QPushButton {{background: {bg}; color: {ink}; border: 1px solid {ink};"
                "font-size: 18px; font-weight: bold; text-align: center; border-radius: 12px;}"
                f"QPushButton:hover {{border: 3px solid {ink};}}"
            )
        free = len(data) - busy
        self.valueBusy.setText(str(busy))
        self.valueFree.setText(str(free))
        self.infoTables.setText(f"{free} boş   •   {busy} dolu     |     İşlem yapmak için bir masa seçin.")

    def select_table(self, number):
        table = self.table_data[number]
        session = table["session_id"]
        if table["items"]:
            QMessageBox.information(self, "Açık adisyon", "Ürün bulunan masa ödeme alınmadan kapatılamaz.")
            return
        action = "açılsın mı?" if session is None else "boş adisyonu kapatılsın mı?"
        if not confirm(self, "Masa işlemi", f"Masa {number} {action}"):
            return
        try:
            if session is None:
                updated = self.service.open_table(number)
            else:
                updated = self.service.close_empty_table(number, session)
            if not updated:
                QMessageBox.information(self, "Masa değişti", "Masanın güncel durumunu kontrol edin.")
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası", "İşlem doğrulanamadı. Masa durumunu yenileyin.")
        self.refresh_tables()

    def change_page(self):
        selected = self.sender()
        self.stackedWidget.setCurrentWidget(self.pages[selected])
        if selected == self.btnMenu:
            self.menu.reload()
        if selected in (self.btnTables, self.btnHome):
            self.refresh_tables()
        for button in self.pages:
            button.setChecked(button == selected)

    def logout(self):
        self.login_window.txtUsername.clear()
        self.login_window.txtPassword.clear()
        self.login_window.show()
        self.login_window.txtUsername.setFocus()
        self.close()
