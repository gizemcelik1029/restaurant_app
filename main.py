import sys
from PyQt5.QtWidgets import QApplication
from views.login import LoginWindow
from views.appearance import setup_appearance


if __name__ == "__main__":
    app = QApplication(sys.argv)
    setup_appearance(app)

    window = LoginWindow()
    window.show()

    sys.exit(app.exec_())
