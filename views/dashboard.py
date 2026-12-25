from pathlib import Path

from PyQt5.QtCore import QDate, QLocale, Qt
from PyQt5.QtWidgets import QHeaderView, QMainWindow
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

    def change_page(self):
        selected = self.sender()
        self.stackedWidget.setCurrentWidget(self.pages[selected])
        for button in self.pages:
            button.setChecked(button == selected)

    def logout(self):
        self.login_window.txtUsername.clear()
        self.login_window.txtPassword.clear()
        self.login_window.show()
        self.login_window.txtUsername.setFocus()
        self.close()
