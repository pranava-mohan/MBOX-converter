# converters/pdf.py (Updated)

import os
from PySide6.QtCore import QObject, Signal, Slot, QTimer
from PySide6.QtWebEngineCore import QWebEnginePage

class QtPdfConverter(QObject):
    """
    A Qt-based converter that uses a QWebEnginePage to print emails to PDF.
    This object MUST be created and live on the main GUI thread.
    It now receives pre-rendered HTML to avoid blocking the UI thread.
    """
    task_completed = Signal()
    finished = Signal()
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue = []
        self._is_running = False
        
        self.page = QWebEnginePage()
        self.page.pdfPrintingFinished.connect(self._on_pdf_printed)
        self.page.loadFinished.connect(self._on_load_finished)
        # Keep track of the path for the current job for error reporting
        self._current_job_path = ""

    # +++ MODIFICATION: The slot now accepts the final HTML and path from the worker +++
    @Slot(str, str)
    def schedule_conversion(self, html_content, output_pdf_path):
        """Public slot to add a pre-rendered HTML conversion job to the queue."""
        self._queue.append({'html': html_content, 'path': output_pdf_path})
        if not self._is_running:
            QTimer.singleShot(0, self.process_queue)

    def process_queue(self):
        """Processes the next item in the queue."""
        if self._is_running or not self._queue:
            return

        self._is_running = True
        task = self._queue.pop(0)

        try:
            self._current_job_path = task['path']
            # This is a non-blocking call. The result is handled in _on_load_finished.
            self.page.setHtml(task['html'])
        except Exception as e:
            error_msg = f"Error setting HTML content for PDF job '{self._current_job_path}': {e}"
            self.error.emit(error_msg)
            self._on_task_done() # Continue with the next item

    def _on_load_finished(self, success):
        """Callback for when the QWebEnginePage has finished loading the HTML."""
        if success:
            # This is also a non-blocking call. Result is in _on_pdf_printed.
            self.page.printToPdf(self._current_job_path)
        else:
            error_msg = f"Failed to load HTML into WebEngine for PDF conversion: {self._current_job_path}"
            self.error.emit(error_msg)
            self._on_task_done()

    def _on_pdf_printed(self, file_path, success):
        """Callback for when the PDF printing operation is complete."""
        if not success:
            error_msg = f"Failed to print PDF to file: {file_path}"
            self.error.emit(error_msg)
        self._on_task_done()

    def _on_task_done(self):
        """Handles the completion of a single task and continues the queue."""
        self.task_completed.emit()
        self._is_running = False

        if self._queue:
            self.process_queue()
        else:
            self.finished.emit()

    # --- DELETED ---
    # The _prepare_html_and_path method has been moved to the ConverterWorker.