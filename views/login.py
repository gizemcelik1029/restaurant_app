from pathlib import Path

from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox
from PyQt5.uic import loadUi
from pymongo.errors import PyMongoError

from database.connection import Database
from database.users import UserService
from views.dashboard import DashboardWindow

BASE_DIR = Path(__file__).resolve().parent.parent


class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        loadUi(str(BASE_DIR / "ui" / "login.ui"), self)
        image_path = BASE_DIR / "assets" / "images" / "kutahya_tile.png"
        if image_path.is_file():
            self.lblImage.setPixmap(QPixmap(str(image_path)))

        self.database = Database()
        self.service = UserService(self.database.users)
        QApplication.instance().aboutToQuit.connect(self.database.close_connection)
        self.btnLogin.clicked.connect(self.login)
        self.txtPassword.returnPressed.connect(self.login)

    def login(self):
        username = self.txtUsername.text().strip()
        password = self.txtPassword.text()
        if not username or not password.strip():
            QMessageBox.warning(self, "Uyarı", "Kullanıcı adı ve şifre boş bırakılamaz.")
            return

        try:
            success = self.service.authenticate(username, password)
        except PyMongoError:
            QMessageBox.warning(self, "Bağlantı hatası", "MongoDB erişimini kontrol edin.")
            return

        self.txtPassword.clear()
        if not success:
            QMessageBox.warning(self, "Giriş başarısız", "Kullanıcı adı veya şifre hatalı.")
            self.txtPassword.setFocus()
            return

        self.dashboard = DashboardWindow(self, username)
        self.dashboard.show()
        self.hide()
