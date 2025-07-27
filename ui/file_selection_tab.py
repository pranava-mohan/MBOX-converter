# ui/file_selection_tab.py
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QPushButton,
    QFileDialog,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QHBoxLayout,
    QMessageBox,
    QHeaderView,
)
from PySide6.QtCore import Qt, Signal, QThread
import os
from workers.file_scanner import FileScannerWorker  # New worker for scanning files


class FileSelectionWindow(QWidget):
    # Signals to communicate with MainWindow for tab switching
    next_step_requested = Signal(list)  # Emits list of selected MBOX file paths

    def __init__(self):
        super().__init__()
        self.selected_mbox_files = []
        self.current_scan_thread = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        ### MODIFICATION START ###
        # --- File/Folder Selection Section (Now Centered) ---

        # 1. We'll use a container for the top section, just like for the tree.
        #    Let's rename 'selection_group_box' to 'selection_container' for clarity.
        selection_container = QWidget()
        selection_layout = QVBoxLayout(selection_container)
        selection_layout.setContentsMargins(0, 0, 0, 0)
        selection_layout.setSpacing(10)

        self.instruction_label = QLabel(
            "Select one or more MBOX files to view and convert."
        )  # Simplified instruction
        self.instruction_label.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #333;"
        )
        self.instruction_label.setWordWrap(True)
        selection_layout.addWidget(self.instruction_label)

        button_layout = QHBoxLayout()
        self.select_files_button = QPushButton("📂 Select Files...")
        self.select_files_button.clicked.connect(self.select_files)
        button_layout.addWidget(self.select_files_button)

        self.select_folder_button = QPushButton("📁 Select Folder...")
        self.select_folder_button.clicked.connect(self.select_folder)
        button_layout.addWidget(self.select_folder_button)
        selection_layout.addLayout(button_layout)

        # 2. Set the fixed width on this container to match the tree view's container.
        selection_container.setFixedWidth(800)

        # 3. Create a horizontal layout to center the container.
        top_centering_layout = QHBoxLayout()
        top_centering_layout.addStretch()
        top_centering_layout.addWidget(selection_container)  # Add our container here
        top_centering_layout.addStretch()

        # 4. Add the new centering layout to the main vertical layout.
        layout.addLayout(top_centering_layout)
        ### MODIFICATION END ###

        # --- File Tree Display Section (This is the corrected part) ---
        self.tree_widget = QTreeWidget()
        self.tree_widget.setHeaderLabels(["File Name", "Path"])
        self.tree_widget.setColumnCount(2)
        # Resize columns to content initially, but allow user to resize
        self.tree_widget.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tree_widget.header().setSectionResizeMode(1, QHeaderView.Stretch)

        self.tree_widget.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree_widget.setStyleSheet(
            """
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #c4c4c4;
                border-radius: 4px;
                padding: 5px;
                font-size: 13px;
                selection-background-color: #e0f0ff;
                selection-color: #333;
                color: #333;
            }
            QHeaderView::section {
                background-color: #e0e0e0;
                padding: 5px;
                border: 1px solid #c4c4c4;
                font-weight: bold;
                color: #333;
            }
        """
        )

        ### MODIFICATION START ###
        # 1. Create a container widget and a layout for it.
        tree_container_widget = QWidget()
        tree_container_layout = QVBoxLayout(tree_container_widget)
        tree_container_layout.setContentsMargins(0, 0, 0, 0)  # No inner margins
        tree_container_layout.addWidget(self.tree_widget)

        # 2. Set the maximum width on the CONTAINER, not the tree itself.
        tree_container_widget.setFixedWidth(800)

        # 3. Create a horizontal layout to center the container widget.
        centering_layout = QHBoxLayout()
        centering_layout.addStretch()
        centering_layout.addWidget(tree_container_widget)  # Add the container here
        centering_layout.addStretch()

        # 4. Add the centering layout to the main vertical layout.
        layout.addLayout(centering_layout)
        ### MODIFICATION END ###

        # --- Status and Action Buttons ---
        self.status_label = QLabel("No files selected.")
        self.status_label.setStyleSheet("font-size: 13px; color: #555;")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        button_row_container = QWidget()
        button_row_layout = QHBoxLayout(button_row_container)
        self.clear_selection_button = QPushButton("Clear Selection")
        self.clear_selection_button.clicked.connect(self.clear_selection)
        self.clear_selection_button.setEnabled(False)
        button_row_layout.addWidget(self.clear_selection_button)

        button_row_layout.addStretch(1)

        self.next_button = QPushButton("Next ▶")
        self.next_button.clicked.connect(self.proceed_to_next_step)
        self.next_button.setEnabled(False)
        button_row_layout.addWidget(self.next_button)

        button_row_container.setFixedWidth(800)

        bottom_centering_layout = QHBoxLayout()
        bottom_centering_layout.addStretch()
        bottom_centering_layout.addWidget(
            button_row_container
        )  # Add our container here
        bottom_centering_layout.addStretch()

        # Add a stretch *before* the buttons to push them to the bottom
        layout.addStretch(1)
        layout.addLayout(bottom_centering_layout)

    def proceed_to_next_step(self):
        """Emits a signal to tell MainWindow to show the preview tab."""
        if not self.selected_mbox_files:
            QMessageBox.warning(
                self,
                "No Files Selected",
                "Please select at least one MBOX file to proceed.",
            )
            return
        # This signal is now connected directly to show_email_preview_tab in MainWindow
        self.next_step_requested.emit(self.selected_mbox_files)

    def update_status(self):
        """Updates the status label and button states based on selected files."""
        count = len(self.selected_mbox_files)
        if count == 0:
            self.status_label.setText("No files selected.")
            self.next_button.setEnabled(False)
            self.clear_selection_button.setEnabled(False)
        else:
            self.status_label.setText(
                f"Selected {count} MBOX file(s). Ready for preview."
            )
            self.next_button.setEnabled(True)
            self.clear_selection_button.setEnabled(True)

    def select_files(self):
        """Opens a file dialog to select multiple MBOX files."""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "Select MBOX Files", "", "MBOX Files (*.mbox);;All Files (*)"
        )
        if file_paths:
            self.add_files_to_tree(file_paths)
        else:
            # If user cancelled or selected no files, ensure status is updated
            self.update_status()

    def select_folder(self):
        """Opens a folder dialog and scans for MBOX files recursively."""
        folder_path = QFileDialog.getExistingDirectory(
            self, "Select Folder Containing MBOX Files"
        )
        if folder_path:
            self.status_label.setText(f"Scanning folder: {folder_path}...")
            self.clear_selection()  # Clear previous selection before scanning new folder
            self.next_button.setEnabled(False)  # Disable next button during scan
            self.select_files_button.setEnabled(False)
            self.select_folder_button.setEnabled(False)

            # Start scanning in a new thread
            self.current_scan_thread = QThread()
            self.scanner_worker = FileScannerWorker(folder_path)
            self.scanner_worker.moveToThread(self.current_scan_thread)

            self.current_scan_thread.started.connect(self.scanner_worker.run)
            self.scanner_worker.file_found.connect(
                self.add_file_to_tree
            )  # Connect to add single file
            self.scanner_worker.finished.connect(self.on_scan_finished)
            self.scanner_worker.error.connect(self.on_scan_error)

            self.current_scan_thread.start()
        else:
            # If user cancelled folder selection, ensure status is updated
            self.update_status()

    def add_file_to_tree(self, file_path):
        """Adds a single MBOX file to the tree widget."""
        if file_path not in self.selected_mbox_files:
            self.selected_mbox_files.append(file_path)
            item = QTreeWidgetItem(self.tree_widget)
            item.setText(0, os.path.basename(file_path))
            item.setText(1, file_path)
            item.setToolTip(0, file_path)  # Show full path on hover
            item.setToolTip(1, file_path)
            item.setData(0, Qt.UserRole, file_path)  # Store full path in item data
            self.tree_widget.addTopLevelItem(item)
            self.update_status()  # Update status immediately after adding a file

    def add_files_to_tree(self, file_paths):
        """Adds a list of MBOX files to the tree widget."""
        for file_path in file_paths:
            if file_path not in self.selected_mbox_files:
                self.selected_mbox_files.append(file_path)
                item = QTreeWidgetItem(self.tree_widget)
                item.setText(0, os.path.basename(file_path))
                item.setText(1, file_path)
                item.setData(0, Qt.UserRole, file_path)  # Store full path in item data
                self.tree_widget.addTopLevelItem(item)
        self.update_status()  # Update status after all files in the list are added

    def on_scan_finished(self):
        """Handles the completion of the file scanning process."""
        self.status_label.setText(
            f"Scan complete. Found {len(self.selected_mbox_files)} MBOX files."
        )
        if len(self.selected_mbox_files) == 0:
            QMessageBox.information(
                self,
                "No MBOX Files Found",
                "No MBOX files were found in the selected folder or its subfolders.",
            )

        self.update_status()  # This will enable the correct buttons
        self.select_files_button.setEnabled(True)
        self.select_folder_button.setEnabled(True)

        self.current_scan_thread.quit()
        self.current_scan_thread.wait()  # Wait for the thread to finish
        self.current_scan_thread.deleteLater()
        self.scanner_worker.deleteLater()

    def on_scan_error(self, error_msg):
        """Handles errors during the file scanning process."""
        QMessageBox.critical(
            self, "Scan Error", f"An error occurred during scanning: {error_msg}"
        )
        self.status_label.setText("Scan failed.")

        self.update_status()  # Update buttons based on any files found before the error
        self.select_files_button.setEnabled(True)
        self.select_folder_button.setEnabled(True)

        self.current_scan_thread.quit()
        self.current_scan_thread.wait()
        self.current_scan_thread.deleteLater()
        self.scanner_worker.deleteLater()

    def on_tree_item_clicked(self, item, column):
        """Handles clicks on items in the tree view. (No longer triggers preview)"""
        # This function is kept for potential future use or if you want to add
        # other actions on item click, but it no longer triggers email preview.
        pass

    def clear_selection(self):
        """Clears all selected files from the tree and the internal list."""
        self.tree_widget.clear()
        self.selected_mbox_files = []
        self.update_status()

    def reset_state(self):
        """Resets the state of the FileSelectionWindow."""
        self.clear_selection()
        self.instruction_label.setText(
            "Select MBOX files or a folder containing MBOX files:"
        )
        self.select_files_button.setEnabled(True)
        self.select_folder_button.setEnabled(True)
