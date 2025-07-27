# ui/email_preview_tab.py
import os
import re
import itertools
from html import escape
import base64
import mimetypes

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHeaderView,
    QAbstractItemView,
    QTreeWidget,
    QTreeWidgetItem,
    QApplication,
    QStyle,
    QStackedWidget,
    QCheckBox,
    QGroupBox,
    QLineEdit,
    QDateEdit,
    QProgressBar,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage

# --- Imports for Animation ---
from PySide6.QtCore import (
    Qt,
    Signal,
    QPropertyAnimation,
    QEasingCurve,
    QDate,
    QObject,
    QThread,
)
from mbox.MBOX import MBOXReader


# +++ NEW WORKER for loading subsequent chunks +++
class ChunkLoaderWorker(QObject):
    """Worker to fetch the next chunk of emails in the background."""

    chunk_loaded = Signal(list)

    def __init__(self, generator, page_size):
        super().__init__()
        self.generator = generator
        self.page_size = page_size

    def run(self):
        # This is the blocking operation that is now off the main thread
        chunk = list(itertools.islice(self.generator, self.page_size))
        self.chunk_loaded.emit(chunk)


# +++ NEW WORKER for applying filters and loading the first chunk +++
class FilterWorker(QObject):
    """Worker to apply new filters and fetch the very first chunk."""

    # Signal will emit: (the_new_generator, the_first_chunk, error_string_if_any)
    filter_finished = Signal(object, list, str)

    def __init__(self, mbox_path, filters, page_size):
        super().__init__()
        self.mbox_path = mbox_path
        self.filters = filters
        self.page_size = page_size

    def run(self):
        try:
            # This is the first blocking operation
            mbox_reader = MBOXReader(self.mbox_path)
            results_generator = mbox_reader.search(**self.filters)

            # This is the second blocking operation
            first_chunk = list(itertools.islice(results_generator, self.page_size))

            self.filter_finished.emit(results_generator, first_chunk, None)
        except Exception as e:
            self.filter_finished.emit(None, [], f"Error applying filter: {e}")


class EmailPreviewTab(QWidget):
    # Signals to navigate
    back_to_selection_requested = Signal()
    proceed_to_conversion_requested = Signal(list)

    def __init__(self):
        super().__init__()
        # --- State Variables ---
        self.unselected_indices_by_path = {}
        self.current_mbox_path = None
        self.results_generator = None
        self.is_loading_chunk = False
        self.all_selected_paths = []
        self.all_results_loaded = False  # Flag to know when to stop loading

        self.current_worker_thread = None
        self.filter_worker = None
        self.chunk_worker = None

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        sidebar_and_main_splitter = QHBoxLayout()
        left_pane = QWidget()
        left_pane.setMaximumWidth(300)
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 0, 0)

        right_pane = QWidget()
        right_pane.setMaximumWidth(300)
        right_layout = QVBoxLayout(right_pane)
        right_layout.setContentsMargins(0, 0, 0, 0)

        tree_label = QLabel("Selected MBOX Files")
        tree_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #333;")
        left_layout.addWidget(tree_label)
        self.mbox_tree = QTreeWidget()
        self.mbox_tree.setHeaderLabel("File System")
        self.mbox_tree.itemClicked.connect(self.on_mbox_file_selected)
        self.mbox_tree.setStyleSheet(
            "QTreeWidget{color:#333;background-color:#fff;border:1px solid #e0e0e0;border-radius:4px}QTreeWidget::item:selected{background-color:#e0f0ff;color:#333}QHeaderView::section{background-color:#f0f0f0;padding:5px;border:none;border-bottom:1px solid #e0e0e0;font-weight:700;color:#333}"
        )
        left_layout.addWidget(self.mbox_tree)

        # --- Filter Group ---
        filter_group = QGroupBox("Filter Emails (Optional)")
        filter_group.setStyleSheet(
            "QGroupBox { font-size: 15px; font-weight: bold; color: #333; }"
        )
        filter_layout = QVBoxLayout()
        filter_group.setLayout(filter_layout)
        filter_layout.addWidget(QLabel("From Address:"))
        self.from_address_input = QLineEdit()
        self.from_address_input.setPlaceholderText("e.g., sender@example.com")
        filter_layout.addWidget(self.from_address_input)
        filter_layout.addWidget(QLabel("To Address:"))
        self.to_address_input = QLineEdit()
        self.to_address_input.setPlaceholderText("e.g., recipient@example.com")
        filter_layout.addWidget(self.to_address_input)
        filter_layout.addWidget(QLabel("Subject Contains:"))
        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText("e.g., important meeting")
        filter_layout.addWidget(self.subject_input)
        date_from_layout = QHBoxLayout()
        date_from_layout.addWidget(QLabel("From:"))
        self.date_from_input = QDateEdit(calendarPopup=True)
        self.date_from_input.setDate(QDate(1950, 1, 1))
        date_from_layout.addWidget(self.date_from_input)
        filter_layout.addLayout(date_from_layout)
        date_to_layout = QHBoxLayout()
        date_to_layout.addWidget(QLabel("To:      "))
        self.date_to_input = QDateEdit(calendarPopup=True)
        self.date_to_input.setDate(QDate.currentDate())
        date_to_layout.addWidget(self.date_to_input)
        filter_layout.addLayout(date_to_layout)
        self.apply_filters_button = QPushButton("Apply Filters")
        self.apply_filters_button.clicked.connect(self.on_filters_changed)
        filter_layout.addWidget(self.apply_filters_button)
        right_layout.addWidget(filter_group)
        right_layout.addStretch(1)

        sidebar_and_main_splitter.addWidget(left_pane)
        self.stacked_widget = QStackedWidget(self)
        sidebar_and_main_splitter.addWidget(self.stacked_widget)
        sidebar_and_main_splitter.addWidget(right_pane)
        main_layout.addLayout(sidebar_and_main_splitter)

        list_container = QWidget()
        list_layout = QVBoxLayout(list_container)
        list_layout.setContentsMargins(10, 0, 0, 0)
        self.status_label = QLabel(
            "Select an MBOX file from the left to view its emails."
        )
        self.status_label.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #333;"
        )
        list_layout.addWidget(self.status_label)

        # --- MODIFIED: Create a stacked layout for the table and loading indicator ---
        self.table_stack = QStackedWidget()
        list_layout.addWidget(self.table_stack)

        # --- Page 0 of stack: The Table ---
        table_widget_container = QWidget()
        table_layout = QVBoxLayout(table_widget_container)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)
        self.email_table = QTableWidget()
        self.email_table.setColumnCount(5)
        self.email_table.setHorizontalHeaderLabels(
            ["", "From", "To", "Subject", "Date"]
        )
        header = self.email_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        self.email_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.email_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.email_table.itemClicked.connect(self.display_email_details)
        self.email_table.setStyleSheet(
            "QTableWidget{color:#333;background-color:#fff;alternate-background-color:#f8f8f8;gridline-color:#e0e0e0}QTableWidget::item{color:#333;padding:5px}QHeaderView::section{background-color:#f0f0f0;padding:5px;border:none;border-bottom:1px solid #e0e0e0;font-weight:700;color:#333}"
        )
        self.email_table.verticalScrollBar().valueChanged.connect(
            self.check_scroll_position
        )
        self.email_table.setCornerButtonEnabled(False)
        table_layout.addWidget(self.email_table)
        self.table_stack.addWidget(table_widget_container)

        # --- Page 1 of stack: The "Applying Filter" Indicator ---
        self.filter_loading_widget = QWidget()
        loading_layout = QVBoxLayout(self.filter_loading_widget)
        loading_layout.setAlignment(Qt.AlignCenter)
        loading_label = QLabel("Applying filters and loading emails...")
        loading_label.setStyleSheet("font-size: 16px; color: #555;")
        loading_bar = QProgressBar()
        loading_bar.setRange(0, 0)  # Indeterminate
        loading_bar.setMaximumWidth(300)
        loading_layout.addWidget(loading_label)
        loading_layout.addWidget(loading_bar)
        self.table_stack.addWidget(self.filter_loading_widget)

        self.loading_more_label = QLabel("Loading more emails...")
        self.loading_more_label.setAlignment(Qt.AlignCenter)
        self.loading_more_label.setStyleSheet(
            "font-style: italic; color: #666; padding: 10px;"
        )
        self.loading_more_label.hide()
        list_layout.addWidget(self.loading_more_label)

        self.stacked_widget.addWidget(list_container)

        # --- Detail View and Animation Setup ---
        self.detail_view_widget = QWidget(self)
        self.detail_view_widget.hide()
        detail_layout = QVBoxLayout(self.detail_view_widget)
        detail_layout.setContentsMargins(10, 0, 0, 0)
        detail_button_layout = QHBoxLayout()
        self.detail_back_button = QPushButton("◀ Back to List")
        self.detail_back_button.clicked.connect(self.slide_out_details)
        detail_button_layout.addWidget(self.detail_back_button)
        detail_button_layout.addStretch(1)
        detail_layout.addLayout(detail_button_layout)
        self.email_body_view = QWebEngineView(parent=self)
        self.web_profile = QWebEngineProfile(parent=self)
        self.web_page = QWebEnginePage(self.web_profile, self.email_body_view)
        self.email_body_view.setPage(self.web_page)
        detail_layout.addWidget(self.email_body_view)
        self.slide_in_animation = QPropertyAnimation(
            self.detail_view_widget, b"geometry"
        )
        self.slide_in_animation.setDuration(300)
        self.slide_in_animation.setEasingCurve(QEasingCurve.InOutQuad)
        self.slide_out_animation = QPropertyAnimation(
            self.detail_view_widget, b"geometry"
        )
        self.slide_out_animation.setDuration(300)
        self.slide_out_animation.setEasingCurve(QEasingCurve.InOutQuad)
        self.slide_out_animation.finished.connect(self.detail_view_widget.hide)
        bottom_button_layout = QHBoxLayout()
        self.back_button = QPushButton("◀ Back to Selection")
        self.back_button.clicked.connect(self.go_back)
        bottom_button_layout.addWidget(self.back_button)
        bottom_button_layout.addStretch(1)
        self.next_button = QPushButton("Next: Conversion Options ▶")
        self.next_button.clicked.connect(self.proceed_to_conversion)
        self.next_button.setEnabled(False)
        bottom_button_layout.addWidget(self.next_button)
        main_layout.addLayout(bottom_button_layout)

    # --- MODIFIED: check_scroll_position now starts the ChunkLoaderWorker ---
    def check_scroll_position(self, value):
        # Conditions to load more:
        # 1. Scrollbar is at the bottom.
        # 2. We are not already loading a chunk.
        # 3. Not all results have been loaded yet.
        scroll_bar = self.email_table.verticalScrollBar()
        if (
            value == scroll_bar.maximum()
            and not self.is_loading_chunk
            and not self.all_results_loaded
        ):
            self.load_next_chunk()

    def on_checkbox_state_changed(self, state):
        checkbox = self.sender()
        message_index = checkbox.property("email_index")
        if self.current_mbox_path not in self.unselected_indices_by_path:
            self.unselected_indices_by_path[self.current_mbox_path] = set()
        unselected_set = self.unselected_indices_by_path[self.current_mbox_path]
        if state == Qt.Checked:
            if message_index in unselected_set:
                unselected_set.remove(message_index)
        else:
            unselected_set.add(message_index)

    def get_filters(self):
        return {
            "from_contains": self.from_address_input.text().strip(),
            "to_contains": self.to_address_input.text().strip(),
            "subject_contains": self.subject_input.text().strip(),
            "date_start": self.date_from_input.date().toPython(),
            "date_end": self.date_to_input.date().toPython(),
        }

    # --- MODIFIED: on_filters_changed now calls the main loading method ---
    def on_filters_changed(self):
        """Reloads the current MBOX file with the new filter criteria."""
        if self.current_mbox_path:
            self.load_emails_from_file(self.current_mbox_path)

    def on_mbox_file_selected(self, item, column):
        file_path = item.data(0, Qt.UserRole)
        if file_path and os.path.isfile(file_path):
            self.load_emails_from_file(file_path)

    # --- MODIFIED: This is now the main driver method that uses the FilterWorker ---
    def load_emails_from_file(self, mbox_path):
        self.stacked_widget.setCurrentIndex(0)
        self.detail_view_widget.hide()

        # Reset state for a new file/filter
        self.email_table.setRowCount(0)
        self.unselected_indices_by_path.setdefault(mbox_path, set()).clear()
        self.all_results_loaded = False
        self.current_mbox_path = mbox_path

        # Show the indeterminate "Applying Filter" indicator
        self.table_stack.setCurrentIndex(1)
        self.apply_filters_button.setEnabled(False)

        filters = self.get_filters()
        PAGE_SIZE = 25

        ### FIX: Assign thread and worker to instance variables ###
        self.current_worker_thread = QThread(parent=self)
        self.filter_worker = FilterWorker(self.current_mbox_path, filters, PAGE_SIZE)
        self.filter_worker.moveToThread(self.current_worker_thread)

        self.filter_worker.filter_finished.connect(self._on_initial_load_finished)
        self.current_worker_thread.started.connect(self.filter_worker.run)
        self.current_worker_thread.finished.connect(
            self.current_worker_thread.deleteLater
        )
        # Clean up the worker after the signal is processed
        self.filter_worker.filter_finished.connect(self.current_worker_thread.quit)
        self.filter_worker.filter_finished.connect(self.filter_worker.deleteLater)

        self.current_worker_thread.start()

    # --- NEW: Slot to handle the result from the FilterWorker ---
    def _on_initial_load_finished(self, generator, first_chunk, error_msg):
        self.table_stack.setCurrentIndex(0)  # Hide loading indicator
        self.apply_filters_button.setEnabled(True)

        if error_msg:
            self.status_label.setText(error_msg)
            return

        self.results_generator = generator
        # Pass the loaded chunk to the table population method
        self._populate_table_with_chunk(first_chunk)

    # --- MODIFIED: This method now starts the ChunkLoaderWorker ---
    def load_next_chunk(self):
        if not self.results_generator or self.is_loading_chunk:
            return

        self.is_loading_chunk = True
        self.loading_more_label.show()  # Show the "Loading more..." label
        PAGE_SIZE = 25

        ### FIX: Assign thread and worker to instance variables ###
        self.current_worker_thread = QThread(parent=self)
        self.chunk_worker = ChunkLoaderWorker(self.results_generator, PAGE_SIZE)
        self.chunk_worker.moveToThread(self.current_worker_thread)

        self.chunk_worker.chunk_loaded.connect(self._on_chunk_loaded)
        self.current_worker_thread.started.connect(self.chunk_worker.run)
        self.current_worker_thread.finished.connect(
            self.current_worker_thread.deleteLater
        )
        # Clean up the worker after the signal is processed
        self.chunk_worker.chunk_loaded.connect(self.current_worker_thread.quit)
        self.chunk_worker.chunk_loaded.connect(self.chunk_worker.deleteLater)

        self.current_worker_thread.start()

    # --- NEW: Slot to handle results from the ChunkLoaderWorker ---
    def _on_chunk_loaded(self, messages_chunk):
        self.is_loading_chunk = False
        self.loading_more_label.hide()
        self._populate_table_with_chunk(messages_chunk)

    # --- NEW: Centralized method to populate the table, called by workers ---
    def _populate_table_with_chunk(self, messages_chunk):
        # If the chunk is empty, it means we've reached the end
        if not messages_chunk:
            self.all_results_loaded = True
            if self.email_table.rowCount() == 0:
                self.status_label.setText(
                    f"No emails found matching filters in {os.path.basename(self.current_mbox_path)}"
                )
            return

        self.email_table.setSortingEnabled(False)
        for idx, msg in messages_chunk:
            row_position = self.email_table.rowCount()
            self.email_table.insertRow(row_position)

            checkbox = QCheckBox()
            checkbox.setProperty("email_index", idx)
            checkbox.setChecked(True)
            checkbox.stateChanged.connect(self.on_checkbox_state_changed)
            cell_widget = QWidget()
            cell_widget.setStyleSheet("background: none;")
            layout = QHBoxLayout(cell_widget)
            layout.addWidget(checkbox)
            layout.setAlignment(Qt.AlignCenter)
            layout.setContentsMargins(0, 0, 0, 0)
            self.email_table.setCellWidget(row_position, 0, cell_widget)

            from_item = QTableWidgetItem(self.decode_header(msg.get("From", "")))
            from_item.setData(Qt.UserRole, msg)

            to_item = QTableWidgetItem(self.decode_header(msg.get("To", "")))
            to_item.setData(Qt.UserRole, msg)
            self.email_table.setItem(row_position, 1, from_item)
            self.email_table.setItem(row_position, 2, to_item)
            self.email_table.setItem(
                row_position,
                3,
                QTableWidgetItem(
                    self.decode_header(msg.get("Subject", "(No Subject)"))
                ),
            )
            self.email_table.setItem(
                row_position, 4, QTableWidgetItem(msg.get("Date", ""))
            )

        self.email_table.setSortingEnabled(True)
        self.status_label.setText(
            f"Showing {self.email_table.rowCount()} emails from {os.path.basename(self.current_mbox_path)}"
        )

    def update_ui_for_selection(self):
        if self.all_selected_paths:
            self.next_button.setText("Next: Conversion Options ▶")
            self.next_button.setEnabled(True)
        else:
            self.next_button.setText("Next: Conversion Options ▶")
            self.next_button.setEnabled(False)

    def slide_in_details(self):
        self.slide_out_animation.stop()
        start_pos = self.stacked_widget.geometry()
        start_pos.setX(self.width())
        self.detail_view_widget.setGeometry(start_pos)
        self.detail_view_widget.show()
        end_pos = self.stacked_widget.geometry()
        self.slide_in_animation.setStartValue(start_pos)
        self.slide_in_animation.setEndValue(end_pos)
        self.slide_in_animation.start()

    def slide_out_details(self):
        self.slide_in_animation.stop()
        start_pos = self.detail_view_widget.geometry()
        end_pos = self.stacked_widget.geometry()
        end_pos.setX(self.width())
        self.slide_out_animation.setStartValue(start_pos)
        self.slide_out_animation.setEndValue(end_pos)
        self.slide_out_animation.start()

    def display_email_details(self, item):
        if item.column() == 0:
            return
        message_item = self.email_table.item(item.row(), 1)
        if not message_item:
            return
        message = message_item.data(Qt.UserRole)
        if not message:
            return
        html_part, plain_part, image_parts = None, None, {}
        for part in message.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get("Content-Disposition"))
            content_id = part.get("Content-ID")
            if content_id and part.get_payload(decode=True):
                image_parts[content_id.strip().strip("<>")] = part
            if ctype == "text/html" and "attachment" not in cdispo:
                html_part = part
            if ctype == "text/plain" and "attachment" not in cdispo:
                plain_part = part
        html_content = ""
        if html_part:
            try:
                payload = html_part.get_payload(decode=True)
                charset = html_part.get_content_charset() or "utf-8"
                html_content = payload.decode(charset, "replace")
            except Exception as e:
                html_content = f"<p>Error decoding HTML: {e}</p>"
        elif plain_part:
            try:
                payload = plain_part.get_payload(decode=True)
                charset = plain_part.get_content_charset() or "utf-8"
                html_content = (
                    f"<pre>{escape(payload.decode(charset, 'replace'))}</pre>"
                )
            except Exception as e:
                html_content = f"<p>Error decoding plain text: {e}</p>"
        if html_content and image_parts:
            for cid, img_part in image_parts.items():
                try:
                    mime_type = (
                        mimetypes.guess_type(img_part.get_filename() or "")[0]
                        or "application/octet-stream"
                    )
                    base64_data = base64.b64encode(
                        img_part.get_payload(decode=True)
                    ).decode("utf-8")
                    html_content = re.sub(
                        f"src=[\"']cid:{re.escape(cid)}[\"']",
                        f'src="data:{mime_type};base64,{base64_data}"',
                        html_content,
                    )
                except Exception as e:
                    print(f"Could not process embedded image with CID {cid}: {e}")
        headers = [f"{k}: {self.decode_header(v)}" for k, v in message.items()]
        header_text = "<pre>" + escape("\n".join(headers)) + "</pre>"
        collapsible_css = """
 <style>
            body { font-family: 'Segoe UI', sans-serif; }
            details {
                border: 1px solid #c4c4c4;
                border-radius: 4px;
                margin-bottom: 1em;
                background-color: #f7f7f7;
            }
            summary {
                font-weight: bold;
                padding: 10px;
                cursor: pointer;
                outline: none;
                background-color: #e9e9e9;
                border-radius: 3px;
                list-style-type: '▼ ';
            }
            details[open] > summary {
                list-style-type: '▲ ';
            }
            summary:hover {
                background-color: #dcdcdc;
            }
            details > pre {
                padding: 10px;
                background-color: #ffffff;
                border-top: 1px solid #c4c4c4;
                margin: 0;
                white-space: pre-wrap;
                word-break: break-all;
            }
        </style>
        """
        collapsible_header_html = (
            f"""<details><summary>View Headers</summary>{header_text}</details>"""
        )
        final_html = f"""<html><head>{collapsible_css}</head><body>{collapsible_header_html}<h2>Body:</h2><hr>{html_content}</body></html>"""
        self.email_body_view.setHtml(final_html)
        self.slide_in_details()

    def set_mbox_files(self, mbox_paths):
        self.reset_ui()
        self.all_selected_paths = mbox_paths
        self.populate_mbox_tree(mbox_paths)
        if mbox_paths:
            self.next_button.setEnabled(True)
            if self.mbox_tree.topLevelItemCount() > 0:
                first_item = self.mbox_tree.topLevelItem(0)
                while first_item.childCount() > 0:
                    first_item = first_item.child(0)
                self.mbox_tree.setCurrentItem(first_item)
                self.on_mbox_file_selected(first_item, 0)

    def populate_mbox_tree(self, file_paths):
        self.mbox_tree.clear()
        nodes = {}
        style = QApplication.style()
        folder_icon = style.standardIcon(QStyle.StandardPixmap.SP_DirClosedIcon)
        file_icon = style.standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        for path in file_paths:
            path = os.path.normpath(path)
            parent_node = self.mbox_tree.invisibleRootItem()
            parts = path.split(os.sep)
            current_path = ""
            for part in parts[:-1]:
                if not current_path:
                    current_path = (
                        part + os.sep
                        if os.name == "nt" and len(part) == 2 and part.endswith(":")
                        else part
                    )
                else:
                    current_path = os.path.join(current_path, part)
                if current_path not in nodes:
                    item = QTreeWidgetItem(parent_node, [part])
                    item.setIcon(0, folder_icon)
                    nodes[current_path] = item
                    parent_node = item
                else:
                    parent_node = nodes[current_path]
            file_name = parts[-1]
            file_item = QTreeWidgetItem(parent_node, [file_name])
            file_item.setIcon(0, file_icon)
            file_item.setData(0, Qt.UserRole, path)
        self.mbox_tree.expandAll()

    def reset_ui(self):
        self.stacked_widget.setCurrentIndex(0)
        self.detail_view_widget.hide()
        self.mbox_tree.clear()
        self.email_table.setRowCount(0)
        self.email_body_view.setHtml(
            "<p>Select an MBOX file and an email to view its content.</p>"
        )

        self.current_mbox_path = None
        self.results_generator = None
        self.all_selected_paths = []
        self.status_label.setText(
            "Select an MBOX file from the left to view its emails."
        )

        self.update_ui_for_selection()
        self.next_button.setEnabled(False)

        self.unselected_indices_by_path.clear()
        self.from_address_input.clear()
        self.to_address_input.clear()
        self.subject_input.clear()
        self.date_from_input.setDate(QDate(1950, 1, 1))
        self.date_to_input.setDate(QDate.currentDate())

        # New state flags
        self.all_results_loaded = False
        self.is_loading_chunk = False
        self.loading_more_label.hide()
        self.table_stack.setCurrentIndex(0)

    def go_back(self):
        self.reset_ui()
        self.back_to_selection_requested.emit()

    def proceed_to_conversion(self):
        if not self.all_selected_paths:
            return
        tasks = []
        filters = self.get_filters()
        for path in self.all_selected_paths:
            unselected_set = self.unselected_indices_by_path.get(path, set())
            tasks.append(
                {
                    "path": path,
                    "filters": filters,
                    "unselected_indices": unselected_set,
                }
            )
        self.proceed_to_conversion_requested.emit(tasks)

    def decode_header(self, header):
        if isinstance(header, bytes):
            try:
                return header.decode("utf-8", "replace")
            except Exception:
                return str(header)
        return str(header)
