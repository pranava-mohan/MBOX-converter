# converters/txt.py
import os
import chardet
from utils.sanitize_filename import sanitize_filename

from utils.header_decoder import decode_email_header

def decode_bytes(value):
    """
    Decodes bytes using chardet to detect encoding, falling back to utf-8.
    Handles non-bytes values by converting them to string.
    """
    if isinstance(value, bytes):
        result = chardet.detect(value)
        return value.decode(result['encoding'] or 'utf-8', errors='ignore')
    return str(value)

def convert_mbox_to_txt(message, output_path, idx):
    """
    Converts a single email message to a TXT file, prioritizing plain text content.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the TXT file should be saved.
        idx (int): The index of the email within its original MBOX file.
    """
    # Use the helper to correctly decode the subject header
    subject = decode_email_header(message.get('subject', ''))
    if not subject:
        subject = f"email_{idx}"

    sanitized_subject = sanitize_filename(subject)
    if not sanitized_subject:
        sanitized_subject = f"email_{idx}"
        
    sanitized_subject = sanitized_subject[:50]

    txt_path = os.path.join(output_path, f"{sanitized_subject}_{idx}.txt")

    try:
        # Build the text content
        output_lines = []

        # Add key headers
        output_lines.append(f"From: {decode_email_header(message.get('from', ''))}")
        output_lines.append(f"To: {decode_email_header(message.get('to', ''))}")
        output_lines.append(f"Date: {decode_email_header(message.get('date', ''))}")
        output_lines.append(f"Subject: {subject}") # Use the already decoded subject
        output_lines.append("-" * 78) # Separator

        # Extract plain text body content
        body_content = ""
        if message.is_multipart():
            for part in message.walk():
                ctype = part.get_content_type()
                cdispo = str(part.get('Content-Disposition'))

                # We only want the plain text part, and not an attachment
                if ctype == 'text/plain' and 'attachment' not in cdispo:
                    try:
                        body_content = decode_bytes(part.get_payload(decode=True))
                        break # Found the plain text body, no need to look further
                    except Exception:
                        pass
        else: # Not a multipart message
            ctype = message.get_content_type()
            if ctype == 'text/plain':
                try:
                    body_content = decode_bytes(message.get_payload(decode=True))
                except Exception:
                    pass

        if not body_content:
            body_content = "(No plain text content found in this email.)"

        output_lines.append(body_content)

        # Write the content to the file using UTF-8 to support all characters
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))

    except Exception as e:
        print(f"Error converting email {idx} to TXT: {e}")