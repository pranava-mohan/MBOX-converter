# converters/msg.py
import os
from email import policy # <--- IMPORT THE POLICY MODULE
from utils.sanitize_filename import sanitize_filename

def convert_mbox_to_msg(message, output_path, idx):
    """
    Converts a single email message to an MSG file (saved as .eml with .msg extension).
    Note: A true .msg file (Outlook Message Format) is complex and requires
    libraries like 'msg-extractor' or 'pypiwin32' (Windows only).
    This implementation saves it as a standard .eml file with a .msg extension,
    which Outlook can often open.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the MSG file should be saved.
        idx (int): The index of the email within its original MBOX file.
    """
    # Sanitize subject for filename, ensuring it's not empty
    subject = message.get('subject', f"email_{idx}")
    
    # We still use the improved sanitize_filename to create a safe filename
    sanitized_subject = sanitize_filename(subject)
    
    # Ensure the filename has a base if sanitization makes it empty
    if not sanitized_subject:
        sanitized_subject = f"email_{idx}"
        
    # Limit subject length for filename
    sanitized_subject = sanitized_subject[:50]

    msg_path = os.path.join(output_path, f"{sanitized_subject}_{idx}.msg")
    
    try:
        with open(msg_path, "wb") as f:
            # Use policy.default to correctly handle Unicode characters in headers/body
            f.write(message.as_bytes(policy=policy.default)) # <--- APPLY THE POLICY HERE
    except Exception as e:
        print(f"Error converting email {idx} to MSG: {e}")