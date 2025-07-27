# converters/csv.py
import os
import csv
import chardet

def decode_bytes(value):
    """
    Decodes bytes using chardet to detect encoding, falling back to utf-8.
    Handles non-bytes values by converting them to string.
    """
    if isinstance(value, bytes):
        result = chardet.detect(value)
        # Use detected encoding or default to 'utf-8' if detection is uncertain
        return value.decode(result['encoding'] or 'utf-8', errors='ignore')
    return str(value)

def convert_mbox_to_csv(message, output_path, idx):
    """
    Converts a single email message to a CSV row and appends it to an
    'emails.csv' file within the specified output_path.
    A header row is written only if the file does not exist.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the CSV file should be saved.
                            This path already includes the MBOX file's stem
                            (e.g., 'output_dir/csv/my_mbox_file_stem').
        idx (int): The index of the email within its original MBOX file.
    """
    # The output_path already includes the MBOX file's stem,
    # so 'emails.csv' will be unique per MBOX file.
    csv_file_path = os.path.join(output_path, "emails.csv")
    file_exists = os.path.exists(csv_file_path)

    try:
        # Open in append mode, create file if it doesn't exist
        with open(csv_file_path, mode="a", encoding="utf-8", newline='') as f:
            writer = csv.writer(f)
            # Write header only if the file is new
            if not file_exists:
                writer.writerow(["Index", "Subject", "From", "To", "Date", "Body"])

            subject = decode_bytes(message.get("subject", ""))
            sender = decode_bytes(message.get("from", ""))
            recipient = decode_bytes(message.get("to", ""))
            date = decode_bytes(message.get("date", ""))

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
                if ctype in ['text/plain', 'text/html']:
                    try:
                        body_content = decode_bytes(message.get_payload(decode=True))
                    except Exception:
                        pass

            if not body_content:
                body_content = "(No readable content)"

            writer.writerow([idx, subject, sender, recipient, date, body_content])

    except Exception as e:
        print(f"Error converting email {idx} to CSV: {e}")
        # In a real application, you might want to log this error more formally
        # or report it back to the UI.
