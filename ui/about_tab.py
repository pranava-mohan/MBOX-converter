# ui/about_tab.py
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout
from PySide6.QtCore import Qt


class AboutWindow(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)  # Set layout directly on self

        layout.setContentsMargins(40, 40, 40, 40)  # Adjust margins for the About page
        layout.setSpacing(15)  # Spacing between items

        title_label = QLabel("About MBOX File Converter")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #0078d7;")
        layout.addWidget(title_label)

        version_label = QLabel("Version: 1.0.0")
        version_label.setAlignment(Qt.AlignCenter)
        version_label.setStyleSheet("font-size: 14px; color: #555;")
        layout.addWidget(version_label)

        # trial_label = QLabel("Currently you're using the free version with limited functionalities (25 emails per .mbox file). Buy a license to convert all emails inside .mbox files")
        # trial_label.setWordWrap(True)
        # trial_label.setAlignment(Qt.AlignCenter)
        # trial_label.setStyleSheet("font-size: 14px; line-height: 1.5; color: #444;")
        # layout.addWidget(trial_label)

        developer_label = QLabel("Developed by Pranava Mohan")
        developer_label.setAlignment(Qt.AlignCenter)
        developer_label.setStyleSheet("font-size: 13px; color: #777;")
        layout.addWidget(developer_label)

        # Add a stretch to push all content to the top-center
        layout.addStretch(1)

        links_container = QWidget()
        links_layout = QVBoxLayout(links_container)

        # Applying inline CSS directly to the <a> tag
        website_label = QLabel(
            'Website: <a href="https://github.com/pranav377/MBOX-converter" style="color: #0078d7; text-decoration: none;">GitHub</a>'
        )
        # website_label.setAlignment(Qt.AlignLeft)
        website_label.setOpenExternalLinks(True)
        # Removed setPalette and setTextFormat calls
        # website_label.setPalette(link_palette)
        # website_label.setTextFormat(Qt.RichText)
        links_layout.addWidget(website_label)

        links_centering_layout = QHBoxLayout()
        links_centering_layout.addStretch()
        links_centering_layout.addWidget(links_container)  # Add our container here
        links_centering_layout.addStretch()

        layout.addLayout(links_centering_layout)

        layout.addStretch(
            1
        )  # This stretch is crucial to push content to the top if window is large
