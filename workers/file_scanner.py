# workers/file_scanner.py
import os
from PySide6.QtCore import QObject, Signal

class FileScannerWorker(QObject):
    file_found = Signal(str) # Emits the path of each found MBOX file
    finished = Signal()
    error = Signal(str)

    def __init__(self, folder_path):
        super().__init__()
        self.folder_path = folder_path
        self._is_cancelled = False

    def run(self):
        """Scans the specified folder and its subfolders for .mbox files."""
        try:
            for root, _, files in os.walk(self.folder_path):
                if self._is_cancelled:
                    break
                for file in files:
                    if self._is_cancelled:
                        break
                    if file.lower().endswith('.mbox'):
                        file_path = os.path.join(root, file)
                        self.file_found.emit(file_path)
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))

    def cancel(self):
        """Sets a flag to stop the scanning process."""
        self._is_cancelled = True

