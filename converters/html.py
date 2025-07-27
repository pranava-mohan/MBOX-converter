# converters/html.py
import os
import chardet
from html import escape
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

def convert_mbox_to_html(message, output_path, idx):
    """
    Converts a single email message to an HTML file.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the HTML file should be saved.
        idx (int): The index of the email within its original MBOX file.
    """
    # Sanitize subject for filename, ensuring it's not empty
    subject = message.get('subject', f"email_{idx}")
    # Basic sanitization for filename, keeping alphanumeric, spaces, underscores, hyphens
    sanitized_subject = "".join(c for c in subject if c.isalnum() or c in (" ", "_", "-")).strip()
    if not sanitized_subject: # Fallback if sanitization results in an empty string
        sanitized_subject = f"email_{idx}"
    # Limit subject length for filename
    sanitized_subject = sanitized_subject[:50]

    # Extract body content: prioritize HTML, then plain text
    body_content = ""
    if message.is_multipart():
        for part in message.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get('Content-Disposition'))
            if ctype == 'text/html' and 'attachment' not in cdispo:
                try:
                    body_content = decode_bytes(part.get_payload(decode=True))
                    break # Found HTML, use it
                except Exception:
                    pass # Fallback to plain text if HTML decoding fails
            elif ctype == 'text/plain' and 'attachment' not in cdispo:
                try:
                    body_content = decode_bytes(part.get_payload(decode=True))
                    # Don't break yet, might find HTML later if iterating
                except Exception:
                    pass
    else:
        ctype = message.get_content_type()
        if ctype == 'text/html':
            try:
                body_content = decode_bytes(message.get_payload(decode=True))
            except Exception:
                pass
        elif ctype == 'text/plain':
            try:
                body_content = decode_bytes(message.get_payload(decode=True))
            except Exception:
                pass

    if not body_content:
        body_content = "(No readable content)"

    headers = [f"{k}: {decode_bytes(v)}" for k, v in message.items()]
    
    # Construct HTML content
    content = "<html><head><meta charset='utf-8'></head><body>\n"
    content += "<h2>Email Headers</h2><pre>" + escape("\n".join(headers)) + "</pre>\n"
    content += "<h2>Email Body</h2>"
    
    # If the body content is HTML, insert it directly. Otherwise, escape it for plain text.
    if message.is_multipart():
        found_html_part = False
        for part in message.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get('Content-Disposition'))
            if ctype == 'text/html' and 'attachment' not in cdispo:
                try:
                    html_payload = part.get_payload(decode=True)
                    charset = part.get_content_charset() or 'utf-8'
                    content += html_payload.decode(charset, errors='ignore')
                    found_html_part = True
                    break
                except Exception:
                    pass
        if not found_html_part: # If no HTML part, or decoding failed, use plain text
            content += "<pre>" + escape(body_content) + "</pre>\n"
    else:
        ctype = message.get_content_type()
        if ctype == 'text/html':
            try:
                html_payload = message.get_payload(decode=True)
                charset = message.get_content_charset() or 'utf-8'
                content += html_payload.decode(charset, errors='ignore')
            except Exception:
                content += "<pre>" + escape(body_content) + "</pre>\n" # Fallback
        else:
            content += "<pre>" + escape(body_content) + "</pre>\n"


    content += "</body></html>"

    html_path = os.path.join(output_path, f"{sanitize_filename(sanitized_subject)}_{idx}.html")
    
    try:
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        print(f"Error converting email {idx} to HTML: {e}")
