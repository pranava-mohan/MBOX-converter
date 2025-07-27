# ui/conversion_tab.py (Updated)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QPushButton,
    QFileDialog,
    QLabel,
    QRadioButton,
    QProgressBar,
    QMessageBox,
    QGroupBox,
    QHBoxLayout,
    QButtonGroup,
    QLineEdit,
)
from PySide6.QtCore import Qt, Signal, QThread
from workers.converter import ConverterWorker
from workers.email_counter import EmailCounterWorker

# +++ IMPORT THE NEW PDF CONVERTER +++
from converters.pdf import QtPdfConverter
import logging
import os
from pathlib import Path


class ConversionWindow(QWidget):
    back_to_selection_requested = Signal()
    conversion_completed_and_acknowledged = Signal()

    def __init__(self):
        super().__init__()

        # --- UI Setup (no changes, code omitted for brevity) ---
        centering_layout = QHBoxLayout(self)
        content_container = QWidget()
        content_container.setFixedWidth(800)
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(15)
        self.conversion_tasks = []
        self.output_dir = None
        self.total_emails_to_convert = 0
        self.current_conversion_thread = None
        self.current_count_thread = None
        self.logger = None
        self.log_file_path = ""
        top_container = QWidget()
        top_layout = QVBoxLayout(top_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(15)
        self.selected_files_label = QLabel(
            "Conversion tasks will be configured in the 'Preview' tab."
        )
        self.selected_files_label.setStyleSheet(
            "font-size: 14px; color: #0078d7; font-weight: bold;"
        )
        top_layout.addWidget(self.selected_files_label)
        format_group = QGroupBox("Select Output Format")
        format_group.setStyleSheet(
            "QGroupBox { font-size: 15px; font-weight: bold; color: #333; }"
        )
        format_layout = QGridLayout()
        format_group.setLayout(format_layout)
        self.format_radio_buttons = {}
        self.format_button_group = QButtonGroup(self)
        self.format_button_group.setExclusive(True)
        formats = ["EML", "PDF", "HTML", "MSG", "CSV", "DOCX", "TXT", "EMLX"]
        for i, fmt in enumerate(formats):
            rb = QRadioButton(fmt)
            rb.setStyleSheet(
                """
                QRadioButton { font-size: 13px; padding: 6px; background-color: #fff; border-radius: 4px; color: #333; }
                QRadioButton:hover { background-color: #e0f0ff; }
                QRadioButton::indicator { width: 14px; height: 14px; border-radius: 7px; border: 1px solid #0078d7; background-color: #fff; }
                QRadioButton::indicator:checked { background-color: #0078d7; border: 1px solid #0078d7; }
                QRadioButton::indicator:unchecked { background-color: #fff; border: 1px solid #aaa; }
            """
            )
            self.format_radio_buttons[fmt] = rb
            self.format_button_group.addButton(rb)
            row, col = divmod(i, 4)
            format_layout.addWidget(rb, row, col)
        top_layout.addWidget(format_group)
        destination_group = QGroupBox("Select Destination")
        destination_group.setStyleSheet(
            "QGroupBox { font-size: 15px; font-weight: bold; color: #333; }"
        )
        destination_layout = QHBoxLayout()
        destination_group.setLayout(destination_layout)
        self.output_path_input = QLineEdit()
        self.output_path_input.setStyleSheet("font-size: 13px;")
        destination_layout.addWidget(self.output_path_input)
        self.browse_button = QPushButton("Browse...")
        self.browse_button.clicked.connect(self.browse_for_output_directory)
        destination_layout.addWidget(self.browse_button)
        top_layout.addWidget(destination_group)
        content_layout.addWidget(top_container)
        content_layout.addStretch(1)
        bottom_container = QWidget()
        bottom_layout = QVBoxLayout(bottom_container)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet(
            "QProgressBar { height: 18px; border-radius: 8px; text-align: center; color: #333; }"
        )
        bottom_layout.addWidget(self.progress_bar)
        self.loading_label = QLabel("")
        self.loading_label.setStyleSheet("color: gray; font-style: italic;")
        self.loading_label.setAlignment(Qt.AlignCenter)
        self.loading_label.hide()
        bottom_layout.addWidget(self.loading_label)
        self.scanning_bar = QProgressBar()
        self.scanning_bar.setRange(0, 0)
        self.scanning_bar.setVisible(False)
        bottom_layout.addWidget(self.scanning_bar)
        action_button_layout = QHBoxLayout()
        self.back_button = QPushButton("◀ Back to Preview")
        self.back_button.clicked.connect(self.back_to_selection_requested.emit)
        action_button_layout.addWidget(self.back_button)
        action_button_layout.addStretch(1)
        self.convert_button = QPushButton("✅ Convert")
        self.convert_button.clicked.connect(self.start_conversion_process)
        self.convert_button.setEnabled(False)
        action_button_layout.addWidget(self.convert_button)
        bottom_layout.addLayout(action_button_layout)
        content_layout.addWidget(bottom_container)
        centering_layout.addStretch()
        centering_layout.addWidget(content_container)
        centering_layout.addStretch()
        self.set_default_output_path()

        # --- MODIFICATION: State variables for tracking completion ---
        self.tasks_completed = 0
        self.worker_is_finished = False
        self.pdf_producer_is_finished = False
        self.pdf_converter = None  # Placeholder for our new converter

    def prepare_for_conversion(self, tasks):
        self.conversion_tasks = tasks
        if self.conversion_tasks:
            num_files = len(self.conversion_tasks)
            self.selected_files_label.setText(
                f"Ready to convert emails from {num_files} MBOX file(s)."
            )
            self.convert_button.setEnabled(True)
        else:
            self.selected_files_label.setText("No MBOX files selected for conversion.")
            self.convert_button.setEnabled(False)
            self.reset_state()
        self.set_default_output_path()

    def set_default_output_path(self):
        desktop_path = Path.home() / "Desktop"
        default_dir = desktop_path / "MBOX_Conversions"
        self.output_path_input.setText(str(default_dir))

    def browse_for_output_directory(self):
        start_dir = self.output_path_input.text()
        if not os.path.isdir(start_dir):
            start_dir = str(Path.home())
        output_dir = QFileDialog.getExistingDirectory(
            self, "Select Destination Folder", start_dir
        )
        if output_dir:
            self.output_path_input.setText(output_dir)

    def selected_formats(self):
        checked_button = self.format_button_group.checkedButton()
        if checked_button:
            return [checked_button.text()]
        return []

    def setup_logger(self, log_path):
        logger = logging.getLogger("MboxConverterLogger")
        logger.setLevel(logging.INFO)
        if logger.hasHandlers():
            for handler in logger.handlers[:]:
                logger.removeHandler(handler)
                handler.close()
        try:
            handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
            formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
            handler.setFormatter(formatter)
            self.logger = logger
        except Exception as e:
            QMessageBox.critical(
                self,
                "Logging Error",
                f"Could not create or write to log file:\n{log_path}\n\nError: {e}",
            )
            self.logger = None

    def start_conversion_process(self):
        if not self.conversion_tasks:
            return
        selected_formats = self.selected_formats()
        if not selected_formats:
            QMessageBox.warning(
                self, "No Format Selected", "Please select an output format."
            )
            return

        output_dir = self.output_path_input.text().strip()
        if not output_dir:
            QMessageBox.warning(
                self, "No Destination", "Please specify a destination folder."
            )
            return

        try:
            Path(output_dir).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            QMessageBox.critical(
                self,
                "Invalid Path",
                f"Could not create or access the destination folder:\n{output_dir}\n\nError: {e}",
            )
            return

        self.output_dir = output_dir
        self.log_file_path = os.path.join(self.output_dir, "conversion_log.txt")

        # --- UI LOCK & PREP ---
        self._set_ui_for_conversion(True)

        # Start the email counter worker (no changes here)
        self.current_count_thread = QThread()
        self.counter_worker = EmailCounterWorker(self.conversion_tasks)
        self.counter_worker.moveToThread(self.current_count_thread)
        self.current_count_thread.started.connect(self.counter_worker.run)
        self.counter_worker.count_updated.connect(self.update_discovery_count)
        self.counter_worker.finished.connect(self.on_count_finished)
        self.counter_worker.error.connect(self.on_count_error)
        self.current_count_thread.start()

    def on_count_finished(self, total_emails_count):
        """This now kicks off the main conversion workers after counting is done."""
        self.loading_label.hide()
        self.scanning_bar.setVisible(False)
        self.total_emails_to_convert = total_emails_count

        self.current_count_thread.quit()
        self.current_count_thread.wait()

        if self.total_emails_to_convert == 0:
            QMessageBox.information(
                self,
                "No Emails to Convert",
                "No emails matched the selected filters and checkboxes.",
            )
            self._set_ui_for_conversion(False)
            return

        # Setup logger
        if self.log_file_path:
            self.setup_logger(self.log_file_path)

        # --- MODIFICATION: Setup progress bar and start actual conversion ---
        self.progress_bar.setMaximum(self.total_emails_to_convert)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.loading_label.setText("🔄 Converting... please wait.")
        self.loading_label.show()

        selected_formats = self.selected_formats()

        # --- MODIFICATION: Initialize completion state trackers ---
        self.tasks_completed = 0
        self.worker_is_finished = False
        # If PDF is not selected, the producer is considered 'finished' from the start.
        self.pdf_producer_is_finished = "PDF" not in selected_formats

        # --- MODIFICATION: Setup the main ConverterWorker ---
        self.current_conversion_thread = QThread()
        self.converter_worker = ConverterWorker(
            self.conversion_tasks, self.output_dir, selected_formats, self.logger
        )
        self.converter_worker.moveToThread(self.current_conversion_thread)

        # The worker's progress is now just a count of non-PDF emails processed.
        # We ignore its value and just increment our main counter.
        self.converter_worker.progress.connect(self._increment_progress)
        self.converter_worker.finished.connect(self._on_worker_finished)
        self.converter_worker.error.connect(self.conversion_failed)

        # --- MODIFICATION: Setup the QtPdfConverter if needed ---
        if not self.pdf_producer_is_finished:
            self.pdf_converter = QtPdfConverter()
            # Delegate PDF tasks from the worker to the PDF converter
            self.converter_worker.pdf_conversion_requested.connect(
                self.pdf_converter.schedule_conversion
            )
            # Update progress when the PDF converter finishes a task
            self.pdf_converter.task_completed.connect(self._increment_progress)
            self.pdf_converter.finished.connect(self._on_pdf_producer_finished)
            self.pdf_converter.error.connect(
                self.conversion_failed
            )  # Log PDF errors too

        self.current_conversion_thread.started.connect(self.converter_worker.run)
        self.current_conversion_thread.start()

    def _set_ui_for_conversion(self, is_converting):
        """Helper to lock/unlock UI elements during conversion."""
        self.loading_label.setText(
            "Discovering emails to convert..." if is_converting else ""
        )
        self.loading_label.setVisible(is_converting)
        self.scanning_bar.setVisible(is_converting)
        self.convert_button.setEnabled(not is_converting)
        self.back_button.setEnabled(not is_converting)
        self.browse_button.setEnabled(not is_converting)
        self.output_path_input.setEnabled(not is_converting)
        for rb in self.format_radio_buttons.values():
            rb.setEnabled(not is_converting)

    def _increment_progress(self):
        """Slot to increment the progress bar from any source."""
        self.tasks_completed += 1
        self.progress_bar.setValue(self.tasks_completed)

    def _on_worker_finished(self):
        """Slot called when the background worker finishes its non-PDF tasks."""
        self.worker_is_finished = True
        self.current_conversion_thread.quit()
        self.current_conversion_thread.wait()
        self._check_if_all_done()

    def _on_pdf_producer_finished(self):
        """Slot called when the QtPdfConverter finishes all its PDF tasks."""
        self.pdf_producer_is_finished = True
        self._check_if_all_done()

    def _check_if_all_done(self):
        """Checks if both the worker and PDF producer are finished."""
        if self.worker_is_finished and self.pdf_producer_is_finished:
            self.loading_label.setText("✅ Conversion complete.")
            msg_box_text = f"Successfully converted {self.tasks_completed} email(s)."
            if self.logger and self.log_file_path:
                msg_box_text += (
                    f"\n\nA detailed log has been saved to:\n{self.log_file_path}"
                )

            QMessageBox.information(self, "Done", msg_box_text)
            self.conversion_completed_and_acknowledged.emit()
            self._set_ui_for_conversion(False)
            # Clean up the PDF converter to release the QWebEnginePage
            if self.pdf_converter:
                self.pdf_converter.deleteLater()
                self.pdf_converter = None

    def conversion_failed(self, error_msg):
        self.loading_label.setText("❌ Conversion failed.")
        QMessageBox.critical(self, "Conversion Error", error_msg)
        self.progress_bar.setVisible(False)
        self.loading_label.hide()
        # Ensure all threads are stopped
        if (
            self.current_conversion_thread
            and self.current_conversion_thread.isRunning()
        ):
            self.current_conversion_thread.quit()
            self.current_conversion_thread.wait()
        self._set_ui_for_conversion(False)

    def on_count_error(self, error_msg):
        self.loading_label.setText("Failed to scan MBOX files.")
        self.scanning_bar.setVisible(False)
        QMessageBox.critical(self, "Error Scanning", error_msg)
        self._set_ui_for_conversion(False)
        if self.current_count_thread:
            self.current_count_thread.quit()

    def update_discovery_count(self, count):
        self.loading_label.setText(f"Discovered {count} emails to convert...")

    def reset_state(self):
        self.conversion_tasks = []
        self.output_dir = None
        self.total_emails_to_convert = 0
        self.selected_files_label.setText(
            "Conversion tasks will be configured in the 'Preview' tab."
        )
        self.convert_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.loading_label.hide()
        self.scanning_bar.setVisible(False)
        if self.format_button_group.checkedButton():
            self.format_button_group.setExclusive(False)
            self.format_button_group.checkedButton().setChecked(False)
            self.format_button_group.setExclusive(True)
        for rb in self.format_radio_buttons.values():
            rb.setEnabled(True)
        self.logger = None
        self.back_button.setEnabled(True)
        self.output_path_input.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.set_default_output_path()
