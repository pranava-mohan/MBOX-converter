# converters/docx.py (Updated to render HTML with Beautiful Soup)

import os
import chardet
from docx import Document
# +++ IMPORT THE BEAUTIFUL SOUP LIBRARY +++
from bs4 import BeautifulSoup
from utils.sanitize_filename import sanitize_filename

def decode_bytes(value):
    """
    Decodes bytes using chardet to detect encoding, falling back to utf-8.
    Handles non-bytes values by converting them to string.
    """
    if isinstance(value, bytes):
        result = chardet.detect(value)
        return value.decode(result['encoding'] or 'utf-8', errors='ignore')
    return str(value)

def convert_mbox_to_docx(message, output_path, idx):
    """
    Converts a single email message to a DOCX file, rendering basic HTML.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the DOCX file should be saved.
        idx (int): The index of the email within its original MBOX file.
    """
    subject = message.get('subject', f"email_{idx}")
    sanitized_subject = "".join(c for c in subject if c.isalnum() or c in (" ", "_", "-")).strip()
    if not sanitized_subject:
        sanitized_subject = f"email_{idx}"
    sanitized_subject = sanitized_subject[:50]

    docx_path = os.path.join(output_path, f"{sanitize_filename(sanitized_subject)}_{idx}.docx")

    try:
        document = Document()
        document.add_heading(subject, level=1)

        document.add_heading('Headers', level=2)
        for k, v in message.items():
            line = f"{k}: {decode_bytes(v)}"
            document.add_paragraph(line)

        document.add_heading('Body', level=2)
        
        # --- MODIFICATION START: INTELLIGENT BODY HANDLING ---
        html_body = None
        plain_body = None

        if message.is_multipart():
            for part in message.walk():
                ctype = part.get_content_type()
                cdispo = str(part.get('Content-Disposition'))
                
                if ctype == 'text/html' and 'attachment' not in cdispo:
                    html_body = decode_bytes(part.get_payload(decode=True))
                elif ctype == 'text/plain' and 'attachment' not in cdispo:
                    plain_body = decode_bytes(part.get_payload(decode=True))
        else:
            ctype = message.get_content_type()
            if ctype == 'text/html':
                html_body = decode_bytes(message.get_payload(decode=True))
            elif ctype == 'text/plain':
                plain_body = decode_bytes(message.get_payload(decode=True))

        # Render the body using the best available content
        if html_body:
            # Use Beautiful Soup to parse the HTML
            soup = BeautifulSoup(html_body, 'html.parser')
            
            # Iterate through major HTML block elements to build the document
            for element in soup.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'div']):
                if element.name.startswith('h'):
                    try:
                        level = int(element.name[1])
                        document.add_heading(element.get_text(strip=True), level=level)
                    except (ValueError, IndexError):
                        # Fallback for invalid heading tags like <h7>
                        p = document.add_paragraph()
                        p.add_run(element.get_text(strip=True)).bold = True
                elif element.name == 'li':
                    document.add_paragraph(
                        element.get_text(strip=True), style='List Bullet'
                    )
                else: # Treat 'p', 'div' as paragraphs
                    p = document.add_paragraph()
                    # Process children to handle inline tags like <b> and <i>
                    for child in element.children:
                        if child.name in ['b', 'strong']:
                            p.add_run(child.get_text()).bold = True
                        elif child.name in ['i', 'em']:
                            p.add_run(child.get_text()).italic = True
                        elif child.name == 'br':
                             p.add_run().add_break()
                        else:
                            # Add text from other tags or raw text strings
                            p.add_run(child.get_text())

        elif plain_body:
            # If only plain text is available, add it directly
            for line in plain_body.splitlines():
                document.add_paragraph(line)
        else:
            # Fallback if no readable body is found
            document.add_paragraph("(No readable content found)")
        # --- MODIFICATION END ---

        document.save(docx_path)
    except Exception as e:
        print(f"Error converting email {idx} to DOCX: {e}")