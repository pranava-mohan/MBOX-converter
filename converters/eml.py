# converters/eml.py
import os
from email import policy
from utils.sanitize_filename import sanitize_filename
from utils.header_decoder import decode_email_header # <--- IMPORT THE NEW HELPER

def convert_mbox_to_eml(message, output_path, idx):
    """
    Converts a single email message to an EML file.
    """
    # Use the new helper to correctly decode the subject header
    subject = decode_email_header(message.get('subject', '')) # <--- USE THE DECODER
    if not subject:
        subject = f"email_{idx}"

    sanitized_subject = sanitize_filename(subject)
    if not sanitized_subject:
        sanitized_subject = f"email_{idx}"

    sanitized_subject = sanitized_subject[:50]

    eml_path = os.path.join(output_path, f"{sanitized_subject}_{idx}.eml")
    
    try:
        with open(eml_path, "wb") as f:
            f.write(message.as_bytes(policy=policy.default))
    except Exception as e:
        # This will now print the corrected, sanitized filename if an error occurs
        print(f"Error converting email {idx} to EML: {e}")