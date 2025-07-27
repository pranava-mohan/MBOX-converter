# ui/main_window.py
from PySide6.QtWidgets import (
    QMainWindow,
    QTabWidget,
    QLabel,
    QToolBar,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QStatusBar,
)
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon

# Import the updated tab modules
from . import file_selection_tab, about_tab, conversion_tab, email_preview_tab
import os

# Determine the base directory of the current script
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Construct the path to the font file. Assumes 'fonts' directory is sibling to 'converters'.
ICON_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "mbox-file-converter.ico"))


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        logo = QIcon()
        logo.addFile(ICON_PATH)

        self.setWindowIcon(logo)
        self.setWindowTitle("MBOX File Converter")
        self.setMinimumSize(800, 684)

        self.setStyleSheet(self.load_styles())

        header_toolbar = QToolBar("Application Header")
        header_toolbar.setIconSize(QSize(16, 16))
        self.addToolBar(Qt.TopToolBarArea, header_toolbar)
        header_container_widget = QWidget()
        header_layout = QVBoxLayout(header_container_widget)
        header_layout.setContentsMargins(10, 1, 10, 1)
        header_layout.setSpacing(2)
        title = QLabel("MBOX File Converter")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: white;")
        header_layout.addWidget(title)
        toolbar_main_layout = QHBoxLayout()
        toolbar_main_layout.addWidget(header_container_widget)
        toolbar_main_layout.addStretch()
        toolbar_wrapper_widget = QWidget()
        toolbar_wrapper_widget.setLayout(toolbar_main_layout)
        toolbar_wrapper_widget.setStyleSheet("background-color: #0078d7; border: none;")
        header_toolbar.addWidget(toolbar_wrapper_widget)
        header_toolbar.setStyleSheet("background-color: #0078d7; border: none;")
        header_toolbar.setMovable(False)
        header_toolbar.setFloatable(False)
        header_toolbar.setContextMenuPolicy(Qt.NoContextMenu)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Main Tab Navigation ---
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet(
            """
            QTabWidget::pane { border: 0px; background-color: #f4f4f4; }
            QTabBar::tab { background: #e0e0e0; border: 1px solid #c4c4c4; border-bottom-color: #e0e0e0; border-top-left-radius: 4px; border-top-right-radius: 4px; min-width: 100px; padding: 8px 15px; margin-right: 6px; font-size: 14px; color: #333; margin-top: 20px; }
            QTabBar::tab:selected { background: #f4f4f4; border-color: #c4c4c4; border-bottom-color: #f4f4f4; color: #333; font-weight: bold; }
            QTabBar::tab:hover:!selected { background: #d0d0d0; }
            """
        )

        # Initialize individual pages
        self.file_selection_page = file_selection_tab.FileSelectionWindow()
        self.email_preview_page = email_preview_tab.EmailPreviewTab()
        self.conversion_page = conversion_tab.ConversionWindow()
        self.about_page = about_tab.AboutWindow()

        # Create the sub-tab widget
        self.mbox_converter_sub_tabs = QTabWidget()

        # Add sub-tabs
        self.file_selection_sub_idx = self.mbox_converter_sub_tabs.addTab(
            self.file_selection_page, "1. Select Files/Folders"
        )
        self.email_preview_sub_idx = self.mbox_converter_sub_tabs.addTab(
            self.email_preview_page, "2. Preview Emails"
        )
        self.conversion_sub_idx = self.mbox_converter_sub_tabs.addTab(
            self.conversion_page, "3. Convert"
        )

        # --- THIS IS THE KEY CHANGE ---
        # DO NOT disable the tabs here. Let them be created and initialized fully.
        # We will lock them programmatically later.

        # Add main tabs
        self.mbox_converter_idx = self.tab_widget.addTab(
            self.mbox_converter_sub_tabs, "MBOX Converter"
        )
        self.about_idx = self.tab_widget.addTab(self.about_page, "About")

        # --- MODIFICATION START: Connect signal directly ---
        # This is cleaner. We connect the signal directly to the final action.
        self.file_selection_page.next_step_requested.connect(
            self.show_email_preview_tab
        )
        # --- MODIFICATION END ---

        self.email_preview_page.back_to_selection_requested.connect(
            self.show_file_selection_sub_tab
        )
        self.email_preview_page.proceed_to_conversion_requested.connect(
            self.show_conversion_sub_tab
        )
        self.conversion_page.back_to_selection_requested.connect(
            self.handle_back_from_conversion
        )
        self.conversion_page.conversion_completed_and_acknowledged.connect(
            self.reset_app_and_show
        )

        # Initially set the current main tab
        self.tab_widget.setCurrentIndex(self.mbox_converter_idx)

        main_layout.addWidget(self.tab_widget)

        # --- MODIFICATION: ADD THE FOOTER ---
        self.footer = QStatusBar()
        self.footer.setStyleSheet(
            "background-color: #0078d7; color: white; font-size: 13px;"
        )

        # We use a label with stretchable properties to center the text
        self.footer_label = QLabel("MBOX File Converter")
        self.footer_label.setAlignment(Qt.AlignCenter)
        self.footer_label.setStyleSheet("color: white;")

        # addWidget can take a stretch parameter
        self.footer.addWidget(self.footer_label, 1)
        self.setStatusBar(self.footer)
        # --- END MODIFICATION ---

        # Show the window last (this is still correct)
        self.showMaximized()

    # +++ ADD THIS NEW METHOD +++
    def lock_navigation_tabs(self, lock_preview=True, lock_convert=True):
        """
        A dedicated method to control which tabs are clickable.
        This is called after the window is shown to prevent layout flickers.
        """
        self.mbox_converter_sub_tabs.setTabEnabled(
            self.email_preview_sub_idx, not lock_preview
        )
        self.mbox_converter_sub_tabs.setTabEnabled(
            self.conversion_sub_idx, not lock_convert
        )

    # +++ MODIFIED: This method now prepares the preview tab correctly +++
    def show_email_preview_tab(self, mbox_paths):
        """
        Switches to the Email Preview sub-tab, enables it, and loads the file tree.
        It explicitly disables the conversion tab, forcing the user to click "Next".
        """
        self.tab_widget.setCurrentIndex(self.mbox_converter_idx)

        # Enable the preview tab so it can be viewed
        self.mbox_converter_sub_tabs.setTabEnabled(self.email_preview_sub_idx, True)

        # CRUCIAL: Disable the conversion tab initially.
        # The user must go through the preview tab and click "Next" to enable it.
        self.mbox_converter_sub_tabs.setTabEnabled(self.conversion_sub_idx, False)

        # Switch to the preview tab
        self.mbox_converter_sub_tabs.setCurrentIndex(self.email_preview_sub_idx)

        # Pass the list of file paths to the preview page to populate its tree
        self.email_preview_page.set_mbox_files(mbox_paths)

    # +++ MODIFIED: This method is now simplified +++
    def show_conversion_sub_tab(self, tasks):
        """
        This method is called when the user clicks 'Next' from the preview tab.
        It enables and switches to the Conversion Options sub-tab.
        """
        self.tab_widget.setCurrentIndex(self.mbox_converter_idx)

        # Enable the conversion tab, making it accessible
        self.mbox_converter_sub_tabs.setTabEnabled(self.conversion_sub_idx, True)

        # Switch the view to the conversion tab
        self.mbox_converter_sub_tabs.setCurrentIndex(self.conversion_sub_idx)

        # --- MODIFIED: Call the correct method with the correct data ---
        self.conversion_page.prepare_for_conversion(tasks)

    # --- MODIFIED: Updated this method ---
    def show_file_selection_sub_tab(self):
        """
        Switches to the Select Files/Folder sub-tab and disables subsequent tabs.
        """
        self.tab_widget.setCurrentIndex(self.mbox_converter_idx)
        self.mbox_converter_sub_tabs.setCurrentIndex(self.file_selection_sub_idx)
        # Disable the tabs that come after selection
        self.mbox_converter_sub_tabs.setTabEnabled(self.email_preview_sub_idx, False)
        self.mbox_converter_sub_tabs.setTabEnabled(self.conversion_sub_idx, False)

        # --- MODIFIED LINE ---
        # Call the new, safe reset methods
        self.email_preview_page.reset_ui()
        # --- END MODIFICATION ---

    # +++ ADDED: New method to handle the back button from the conversion tab +++
    def handle_back_from_conversion(self):
        """Decides whether to go back to preview or selection."""
        # If the preview tab is enabled, it means we came from there
        if self.mbox_converter_sub_tabs.isTabEnabled(self.email_preview_sub_idx):
            self.mbox_converter_sub_tabs.setCurrentIndex(self.email_preview_sub_idx)
        else:  # Otherwise, we came from bulk selection
            self.show_file_selection_sub_tab()

    # --- MODIFIED: Updated this method ---
    def reset_app_and_show(self):
        """
        Resets all relevant tabs and navigates back to the start.
        """
        self.conversion_page.reset_state()

        # --- MODIFIED LINES ---
        self.email_preview_page.reset_ui()
        # --- END MODIFICATION ---

        self.file_selection_page.reset_state()

        self.tab_widget.setCurrentIndex(self.mbox_converter_idx)
        self.mbox_converter_sub_tabs.setCurrentIndex(self.file_selection_sub_idx)
        # Disable the tabs that come after selection
        self.mbox_converter_sub_tabs.setTabEnabled(self.email_preview_sub_idx, False)
        self.mbox_converter_sub_tabs.setTabEnabled(self.conversion_sub_idx, False)

    def load_styles(self):
        return """
        QWidget {
            background-color: #f4f4f4;
            font-family: 'Segoe UI', sans-serif;
        }
        QPushButton {
            background-color: #0078d7;
            color: white;
            padding: 10px 18px;
            font-size: 14px;
            border: none;
            border-radius: 6px;
        }
        QPushButton:hover {
            background-color: #005ea6;
        }
        QPushButton:disabled {
            background-color: #cccccc;
            color: #666;
        }
        QCheckBox {
            padding: 4px;
        }
        QProgressBar {
            background-color: #ddd;
        }
        QProgressBar::chunk {
            background-color: #0078d7;
            border-radius: 8px;
        }
        QLabel {
            color: #333;
        }
        QTreeView, QTreeWidget {
            background-color: #ffffff;
            border: 1px solid #c4c4c4;
            border-radius: 4px;
            padding: 5px;
            font-size: 13px;
            selection-background-color: #e0f0ff;
            selection-color: #333;
        }
        QHeaderView::section {
            background-color: #e0e0e0;
            padding: 5px;
            border: 1px solid #c4c4c4;
            font-weight: bold;
        }
        QGroupBox {
            border: 1px solid #c4c4c4;
            border-radius: 4px;
            margin-top: 10px;
            padding-top: 10px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 3px;
            background-color: #f4f4f4;
            color: #0078d7;
            font-weight: bold;
        }
        QLineEdit, QDateEdit { /* Added styling for QLineEdit and QDateEdit */
            background-color: #ffffff;
            border: 1px solid #c4c4c4;
            border-radius: 4px;
            padding: 5px;
            color: #333; /* Set text color to a dark gray */
        }
        QLineEdit:focus, QDateEdit:focus {
            border: 1px solid #0078d7; /* Highlight border on focus */
        }
        """
