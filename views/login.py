from pathlib import Path
from PyQt5.QtWidgets import QMainWindow, QMessageBox
from PyQt5.QtGui import QPixmap
from PyQt5.uic import loadUi


BASE_DIR = Path(__file__).resolve().parent.parent


class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # Arayüz dosyasını yükle
        loadUi(str(BASE_DIR / "ui" / "login.ui"), self)

        # Çini görselini yükle
        image_path = BASE_DIR / "assets" / "images" / "kutahya_tile.png"
        self.lblImage.setPixmap(QPixmap(str(image_path)))

        # Buton bağlantıları
        self.btnLogin.clicked.connect(self.login)
        self.txtPassword.returnPressed.connect(self.login)

    def login(self):
        username = self.txtUsername.text().strip()
        password = self.txtPassword.text()

        if not username or not password.strip():
            QMessageBox.warning(
                self,
                "Uyarı",
                "Kullanıcı adı ve şifre boş bırakılamaz."
            )
            return

        QMessageBox.information(
            self,
            "Bilgi",
            "Giriş alanları dolduruldu."
        )