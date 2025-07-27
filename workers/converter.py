# workers/converter.py (Updated)

from PySide6.QtCore import QObject, Signal
from converters.eml import convert_mbox_to_eml
from converters.html import convert_mbox_to_html
from converters.docx import convert_mbox_to_docx
from converters.csv import convert_mbox_to_csv
from converters.msg import convert_mbox_to_msg
from converters.txt import convert_mbox_to_txt
from converters.emlx import convert_mbox_to_emlx
from mbox.MBOX import MBOXReader
from pathlib import Path
import os
import logging
# +++ NEW IMPORTS (moved from the PDF converter) +++
from html import escape
import base64
import mimetypes
import re
from utils.sanitize_filename import sanitize_filename
from utils.header_decoder import decode_email_header


class ConverterWorker(QObject):
    progress = Signal(int)
    finished = Signal()
    error = Signal(str)
    
    # +++ MODIFICATION: The signal now carries pre-rendered HTML and the full output path +++
    pdf_conversion_requested = Signal(str, str) # Emits (html_content, output_pdf_path)

    def __init__(self, conversion_tasks, output_dir, selected_formats, logger=None):
        super().__init__()
        self.tasks = conversion_tasks
        self.output_dir = output_dir
        self.selected_formats = selected_formats
        self.logger = logger
        self._is_cancelled = False
        
    # +++ NEW METHOD: Contains the HTML preparation logic, now running in the background +++
    def _prepare_pdf_html_and_path(self, message, output_path, idx):
        """
        Generates the full HTML content for an email and determines the output PDF file path.
        This method runs in the worker thread to avoid blocking the UI.
        """
        try:
            subject = decode_email_header(message.get('subject', f"email_{idx}"))
            sanitized_subject = sanitize_filename(subject) or f"email_{idx}"
            pdf_path = os.path.join(output_path, f"{sanitized_subject}_{idx}.pdf")

            # --- HTML Body Generation (handles embedded images) ---
            html_part, plain_part, image_parts = None, None, {}
            for part in message.walk():
                ctype = part.get_content_type()
                cdispo = str(part.get('Content-Disposition'))
                content_id = part.get('Content-ID')
                if content_id and part.get_payload(decode=True):
                    image_parts[content_id.strip().strip('<>')] = part
                if ctype == 'text/html' and 'attachment' not in cdispo:
                    html_part = part
                if ctype == 'text/plain' and 'attachment' not in cdispo:
                    plain_part = part
            
            body_content = ""
            if html_part:
                try:
                    payload = html_part.get_payload(decode=True)
                    charset = html_part.get_content_charset() or 'utf-8'
                    body_content = payload.decode(charset, 'replace')
                except Exception as e:
                    body_content = f"<p>Error decoding HTML: {e}</p>"
            elif plain_part:
                try:
                    payload = plain_part.get_payload(decode=True)
                    charset = plain_part.get_content_charset() or 'utf-8'
                    body_content = f"<pre>{escape(payload.decode(charset, 'replace'))}</pre>"
                except Exception as e:
                    body_content = f"<p>Error decoding plain text: {e}</p>"

            # Embed images using CID and Base64
            if body_content and image_parts:
                for cid, img_part in image_parts.items():
                    try:
                        mime_type = mimetypes.guess_type(img_part.get_filename() or '')[0] or 'application/octet-stream'
                        base64_data = base64.b64encode(img_part.get_payload(decode=True)).decode('utf-8')
                        body_content = re.sub(f'src=["\']cid:{re.escape(cid)}["\']', f'src="data:{mime_type};base64,{base64_data}"', body_content, flags=re.IGNORECASE)
                    except Exception:
                        continue 

            # --- Header and Final HTML Assembly ---
            headers = [f"{k}: {decode_email_header(v)}" for k, v in message.items()]
            header_html = "<h2>Email Headers</h2><pre>" + escape("\n".join(headers)) + "</pre>"
            
            final_html = f"""
            <html>
                <head><meta charset='utf-8'></head>
                <body style="font-family: sans-serif;">
                    {header_html}
                    <h2>Email Body</h2>
                    <hr>
                    {body_content or "(No readable content)"}
                </body>
            </html>
            """
            return final_html, pdf_path
        except Exception as e:
            if self.logger:
                self.logger.error(f"Failed to prepare HTML for email index {idx}: {e}", exc_info=True)
            self.error.emit(f"Failed to prepare HTML for email index {idx}: {e}")
            return None, None

    def run(self):
        if self.logger:
            self.logger.info("="*50)
            self.logger.info(f"Starting new conversion process.")
            self.logger.info(f"Output Directory: {self.output_dir}")
            self.logger.info(f"Selected Formats: {', '.join(self.selected_formats)}")
            self.logger.info("="*50)

        try:
            non_pdf_emails_converted = 0
            
            conversion_functions = {
                "EML": convert_mbox_to_eml, "HTML": convert_mbox_to_html,
                "MSG": convert_mbox_to_msg, "CSV": convert_mbox_to_csv, "DOCX": convert_mbox_to_docx,
                "TXT": convert_mbox_to_txt, "EMLX": convert_mbox_to_emlx
            }

            for task in self.tasks:
                if self._is_cancelled: break

                mbox_path = task['path']
                unselected_indices = task['unselected_indices']
                filters = task['filters']
                
                if self.logger: self.logger.info(f"Processing MBOX file: {mbox_path}")

                try:
                    mbox = MBOXReader(mbox_path)
                except Exception as e:
                    error_msg = f"Could not open MBOX file {os.path.basename(mbox_path)}: {str(e)}"
                    if self.logger: self.logger.error(error_msg, exc_info=True)
                    self.error.emit(error_msg)
                    continue

                output_subdirs = {}
                for fmt in self.selected_formats:
                    fmt_output_dir = Path(self.output_dir) / fmt.lower() / Path(mbox_path).stem
                    fmt_output_dir.mkdir(parents=True, exist_ok=True)
                    output_subdirs[fmt] = fmt_output_dir

                for i, message in mbox.search(**filters):
                    if self._is_cancelled: break

                    if i in unselected_indices:
                        if self.logger: self.logger.info(f"Skipping unchecked email index {i} from {os.path.basename(mbox_path)}.")
                        continue

                    has_non_pdf_task = False
                    for fmt in self.selected_formats:
                        if self._is_cancelled: break
                        
                        if fmt == "PDF":
                            # +++ MODIFICATION: Prepare HTML here in the worker thread +++
                            html_content, pdf_path = self._prepare_pdf_html_and_path(message, str(output_subdirs[fmt]), i)
                            if html_content and pdf_path:
                                # For PDF, emit the prepared content to the main thread.
                                self.pdf_conversion_requested.emit(html_content, pdf_path)
                        else:
                            has_non_pdf_task = True
                            try:
                                conversion_functions[fmt](message, output_subdirs[fmt], i)
                                if self.logger: self.logger.info(f"Successfully converted email index {i} from {os.path.basename(mbox_path)} to {fmt}.")
                            except Exception as e:
                                if self.logger:
                                    self.logger.exception(f"Error converting email index {i} from {os.path.basename(mbox_path)} to {fmt}.")
                                pass
                    
                    if has_non_pdf_task:
                        non_pdf_emails_converted += 1
                        self.progress.emit(non_pdf_emails_converted)
            
            self.finished.emit()

        except Exception as e:
            if self.logger: self.logger.critical("A critical error occurred during the conversion process.", exc_info=True)
            self.error.emit(str(e))

    def cancel(self):
        self._is_cancelled = True