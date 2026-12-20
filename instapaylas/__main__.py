import sys

from PySide6.QtWidgets import QApplication

from instapaylas.config import load_config
from instapaylas.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow(load_config())
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
