# main.py
import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.lock_navigation_tabs(lock_preview=True, lock_convert=True)
    window.show()
    sys.exit(app.exec())
