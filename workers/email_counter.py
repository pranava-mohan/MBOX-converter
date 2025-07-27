# workers/email_counter.py
from PySide6.QtCore import Signal, QThread
import os
from mbox.MBOX import MBOXReader

class EmailCounterWorker(QThread):
    count_updated = Signal(int)
    finished = Signal(int)
    error = Signal(str)

    def __init__(self, conversion_tasks):
        super().__init__()
        self.tasks = conversion_tasks
        self._is_cancelled = False

    def run(self):
        UPDATE_INTERVAL = 250
        try:
            total_emails_to_convert = 0
            for task in self.tasks:
                if self._is_cancelled: break

                mbox_path = task['path']
                unselected_indices = task['unselected_indices']
                filters = task['filters']

                if not os.path.exists(mbox_path):
                    self.error.emit(f"MBOX file not found: {mbox_path}")
                    continue

                try:
                    mbox = MBOXReader(mbox_path)
                    
                    # --- MODIFICATION: Use the search method, just like the converter! ---
                    for i, message in mbox.search(**filters):
                        if self._is_cancelled: break

                        # The logic is now identical to the converter worker.
                        if i in unselected_indices:
                            continue

                        # If it passes the check, count it.
                        total_emails_to_convert += 1

                        if total_emails_to_convert % UPDATE_INTERVAL == 0:
                            self.count_updated.emit(total_emails_to_convert)

                except Exception as e:
                    self.error.emit(f"Error reading MBOX file {os.path.basename(mbox_path)}: {str(e)}")
                    continue

            self.count_updated.emit(total_emails_to_convert)
            self.finished.emit(total_emails_to_convert)

        except Exception as e:
            self.error.emit(str(e))

    def cancel(self):
        self._is_cancelled = True