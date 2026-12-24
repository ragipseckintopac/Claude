import sys

from PySide6.QtWidgets import QApplication

from instapaylas import prefs
from instapaylas.config import load_config
from instapaylas.ui.main_window import MainWindow
from instapaylas.ui.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    apply_theme(app, prefs.load_theme())

    def follow_system(*_):
        if prefs.load_theme() == "system":
            apply_theme(app, "system")

    try:
        app.styleHints().colorSchemeChanged.connect(follow_system)
    except AttributeError:
        pass
    window = MainWindow(load_config())
    from instapaylas.addons import install_addons; install_addons(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
