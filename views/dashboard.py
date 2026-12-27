from datetime import datetime, timezone
from database.payments import PaymentService, TURKEY
from views.payment import PaymentHistory
from pathlib import Path
from views.staff import StaffPanel
from views.activity import ActivityPanel
from database.activity import sync_activity
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import QHeaderView, QMainWindow
from PyQt5.QtWidgets import QGridLayout, QMessageBox, QPushButton, QSizePolicy
from pymongo.errors import PyMongoError
from database.tables import TableService
from database.transfers import TransferService
from views.dialogs import confirm
from views.menu import MenuPanel
from views.order import OrderDialog
from database.orders import total_kurus, money
from PyQt5.QtWidgets import QTableWidgetItem
from PyQt5.uic import loadUi


BASE_DIR = Path(__file__).resolve().parent.parent


class DashboardWindow(QMainWindow):
    def __init__(self, login_window, account):
        super().__init__()
        loadUi(str(BASE_DIR / "ui" / "dashboard.ui"), self)
        self.login_window = login_window
        self.account = account
        username = account["username"]
        self.admin = account["role"] == "admin"
        self.cardRevenue.setVisible(self.admin)
        self.btnReports.setVisible(self.admin)
        self.btnMenu.setText("Menü Yönetimi" if self.admin else "Menü")
        self.setAttribute(Qt.WA_DeleteOnClose)

        self.lblWelcome.setTextFormat(Qt.PlainText)
        self.lblWelcome.setText(f"Hoş geldiniz, {username}")
        self.tblOrders.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        # Her düğmeyi Designer'daki ilgili sayfayla eşleştir.
        self.pages = {
            self.btnHome: self.pageHome,
            self.btnTables: self.pageTables,
            self.btnMenu: self.pageMenu,
        }
        if self.admin:
            self.staff = StaffPanel(login_window.service, account)
            self.stackedWidget.addWidget(self.staff)
            self.btnStaff = QPushButton("Personel")
            self.btnStaff.setCheckable(True)
            self.sidebarLayout.insertWidget(self.sidebarLayout.indexOf(self.btnReports) + 1, self.btnStaff)
            self.pages[self.btnReports] = self.pageReports
            self.pages[self.btnStaff] = self.staff
            self.activity = ActivityPanel(login_window.database.tables, self.check_access)
            self.stackedWidget.addWidget(self.activity)
            self.btnActivity = QPushButton("İşlem Geçmişi")
            self.btnActivity.setCheckable(True)
            self.sidebarLayout.insertWidget(self.sidebarLayout.indexOf(self.btnStaff) + 1, self.btnActivity)
            self.pages[self.btnActivity] = self.activity
        for button in self.pages:
            button.clicked.connect(self.change_page)
        self.btnLogout.clicked.connect(self.logout)

        self.username = username
        self.payments = PaymentService(login_window.database, self.check_access)
        self.infoReports.hide()
        self.reportsLayout.takeAt(self.reportsLayout.count() - 1)
        if self.admin:
            self.history = PaymentHistory(self.payments)
            self.reportsLayout.addWidget(self.history)
        self.setup_tables()
        self.infoMenu.hide()
        self.menuLayout.takeAt(self.menuLayout.count() - 1)
        self.menu = MenuPanel(self.login_window.database.products, self.admin, self.check_access)
        self.menuLayout.addWidget(self.menu)

        self.session_timer = QTimer(self)
        self.session_timer.timeout.connect(self.check_session)
        self.session_timer.start(15000)
        self.duration_timer = QTimer(self)
        self.duration_timer.timeout.connect(self.update_durations)
        self.duration_timer.start(30000)

    def check_access(self, admin=False):
        self.login_window.service.check(self.account, admin)

    def check_session(self):
        try:
            self.check_access()
        except PyMongoError:
            return
        except PermissionError:
            self.session_timer.stop()
            if QApplication.activeModalWidget() is not None:
                QApplication.activeModalWidget().reject()
                self.session_timer.start(250)
                return
            self.logout()

    def setup_tables(self):
        self.service = TableService(self.login_window.database.tables, self.username)
        self.tables_ready = False
        self.transfers = TransferService(self.service.tables, self.check_access, self.username)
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
        self.tblOrders.itemDoubleClicked.connect(lambda item: self.select_table(item.data(Qt.UserRole)))
        self.refresh_tables()

    def refresh_revenue(self):
        today = datetime.now(TURKEY).date()
        self.lblDate.setText(QLocale(QLocale.Turkish).toString(QDate(today), "d MMMM yyyy, dddd"))
        if not self.admin:
            return
        try:
            receipts = self.payments.for_day(today)
            revenue = sum(receipt["total_kurus"] for receipt in receipts)
            amount = money(revenue)
            self.valueRevenue.setText(amount)
            size = 27 if len(amount) <= 10 else 19 if len(amount) <= 14 else 15
            self.valueRevenue.setStyleSheet(f"font-size: {size}px;")
        except (PermissionError, PyMongoError):
            self.valueRevenue.setText("—")

    def refresh_tables(self):
        self.refresh_revenue()
        try:
            if not self.tables_ready:
                self.service.initialize()
                self.tables_ready = True
            self.transfers.recover()
            sync_activity(self.service.tables)
            data = self.service.list_tables()
        except PyMongoError:
            data = []

        if len(data) != len(self.table_buttons):
            self.table_data = {}
            self.tables_ready = False
            self.tblOrders.setRowCount(0)
            self.lblHint.setText("Siparişler yüklenemedi.")
            self.valueOrders.setText("—")
            self.valueBusy.setText("—")
            self.valueFree.setText("—")
            self.infoTables.setText("Masalar yüklenemedi. MongoDB bağlantısını kontrol edip yenileyin.")
            for number, button in self.table_buttons.items():
                button.setEnabled(False)
                button.setText(f"Masa {number}\nVeri yok")
                button.setStyleSheet("background: #E1E7ED; color: #344C61; text-align: center;")
            return

        self.show_orders(data)
        self.table_data = {table["_id"]: table for table in data}
        busy = 0
        for number, table in self.table_data.items():
            occupied = table["session_id"] is not None
            if occupied:
                busy += 1
                status, bg, ink = "Dolu", "#FCE9E6", "#9E342C"
            else:
                status, bg, ink = "Boş", "#E1F5EF", "#096753"
            if table["items"]:
                status += "\n" + money(total_kurus(table["items"]))
            button = self.table_buttons[number]
            button.setEnabled(True)
            button.setToolTip("")
            button.setText(f"Masa {number}\n{status}")
            button.setStyleSheet(
                f"QPushButton {{background: {bg}; color: {ink}; border: 1px solid {ink};"
                "font-size: 16px; padding: 3px; font-weight: bold; text-align: center; border-radius: 12px;}"
                f"QPushButton:hover {{border: 3px solid {ink};}}"
            )
        self.update_durations()
        free = len(data) - busy
        self.valueBusy.setText(str(busy))
        self.valueFree.setText(str(free))
        self.infoTables.setText(f"{free} boş   •   {busy} dolu     |     İşlem yapmak için bir masa seçin.")

    def update_durations(self):
        now = datetime.now(timezone.utc)
        for number, table in self.table_data.items():
            if not table.get("session_id") or not table.get("opened_at"):
                continue
            opened = table["opened_at"]
            if opened.tzinfo is None:
                opened = opened.replace(tzinfo=timezone.utc)
            minutes = max(0, int((now - opened).total_seconds() // 60))
            hours, rest = divmod(minutes, 60)
            duration = f"{hours} sa {rest} dk" if hours else f"{rest} dk"
            button = self.table_buttons[number]
            waiter = table.get("first_waiter")
            if not waiter:
                waiter = "Kayıt yok" if table["items"] or "first_waiter" in table else "Sipariş bekleniyor"
            button.setToolTip(waiter)
            label = button.fontMetrics().elidedText(waiter, Qt.ElideRight, max(110, button.width() - 20))
            label = label.replace("&", "&&")
            text = f"Masa {number}\n{label}\nDolu • {duration}"
            if table["items"]:
                text += "\n" + money(total_kurus(table["items"]))
            self.table_buttons[number].setText(text)

    def show_orders(self, data):
        orders = [table for table in data if table["items"]]
        self.valueOrders.setText(str(len(orders)))
        self.tblOrders.setRowCount(len(orders))
        for row, table in enumerate(orders):
            items = table["items"]
            opened = table["opened_at"]
            if opened.tzinfo is None:
                opened = opened.replace(tzinfo=timezone.utc)
            time = opened.astimezone().strftime("%H:%M")
            count = sum(item["quantity"] for item in items)
            values = [f"Masa {table['_id']}", time, str(count), money(total_kurus(items))]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setData(Qt.UserRole, table["_id"])
                self.tblOrders.setItem(row, col, cell)
        self.lblHint.setText("Adisyonu açmak için satıra çift tıklayın." if orders else "Aktif sipariş yok.")

    def select_table(self, number):
        try:
            self.check_access()
            table = self.service.tables.find_one({"_id": number, "incoming": None, "outgoing": None})
            if not table:
                QMessageBox.warning(self, "Masa", "Masa bulunamadı. Masaları yenileyin.")
                return
            if table["session_id"] is None:
                if not confirm(self, "Masa işlemi", f"Masa {number} açılsın mı?"):
                    return
                self.check_access()
                if not self.service.open_table(number):
                    QMessageBox.information(self, "Masa değişti", "Masanın güncel durumunu kontrol edin.")
                    return
                table = self.service.tables.find_one({"_id": number, "incoming": None, "outgoing": None})
            if table and table["session_id"] is not None:
                dialog = OrderDialog(self, table)
                dialog.exec_()
                dialog.deleteLater()
        except PermissionError:
            self.check_session()
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası", "Masa ve menü verilerini kontrol edin.")
        finally:
            self.refresh_tables()

    def change_page(self):
        selected = self.sender()
        if selected not in self.pages:
            return
        if self.admin and selected == self.btnStaff:
            self.staff.reload()
        if self.admin and selected == self.btnActivity:
            self.activity.reload()
        self.stackedWidget.setCurrentWidget(self.pages[selected])
        if selected == self.btnReports:
            self.history.reload()
        if selected == self.btnMenu:
            self.menu.reload()
        if selected in (self.btnTables, self.btnHome):
            self.refresh_tables()
        for button in self.pages:
            button.setChecked(button == selected)

    def logout(self):
        self.session_timer.stop()
        self.duration_timer.stop()
        self.login_window.txtPassword.clear()
        self.login_window.show()
        self.login_window.txtPassword.setFocus()
        self.close()

