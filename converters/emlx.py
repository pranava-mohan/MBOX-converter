# converters/emlx.py
import os
from email import policy
import plistlib  # Standard library for handling Apple's plist files
import time
from utils.sanitize_filename import sanitize_filename
from utils.header_decoder import decode_email_header

def convert_mbox_to_emlx(message, output_path, idx):
    """
    Converts a single email message to an EMLX file, compatible with Apple Mail.
    An .emlx file is the standard email content followed by an XML property list.

    Args:
        message (email.message.Message): The email message object to convert.
        output_path (Path): The directory where the EMLX file should be saved.
        idx (int): The index of the email within its original MBOX file.
    """
    subject = decode_email_header(message.get('subject', ''))
    if not subject:
        subject = f"email_{idx}"

    sanitized_subject = sanitize_filename(subject)
    if not sanitized_subject:
        sanitized_subject = f"email_{idx}"
        
    sanitized_subject = sanitized_subject[:50]

    # The filename for emlx is typically just the index number.
    emlx_path = os.path.join(output_path, f"{idx}.emlx")
    
    try:
        # Get the raw email content bytes using the correct policy
        email_bytes = message.as_bytes(policy=policy.default)
        
        # --- Create the XML Plist Metadata ---
        # We'll create a dictionary with some basic flags Apple Mail uses.
        plist_data = {
            'date-sent': time.time(), # Use current time as a fallback
            'flags': 8590195713, # A common default for a read message
            'sender': decode_email_header(message.get('from', '')),
            'subject': subject,
            # 'to' is also a common field you could add here
        }

        # The actual plist is written as bytes
        plist_bytes = plistlib.dumps(plist_data)

        # The final .emlx file is: [byte_count_of_email][email_bytes][plist_bytes]
        with open(emlx_path, "wb") as f:
            # 1. Write the byte count of the email body, followed by a space
            f.write(str(len(email_bytes)).encode('ascii'))
            f.write(b' ') # Separator
            
            # 2. Write the actual email content
            f.write(email_bytes)
            
            # 3. Write the XML property list
            f.write(plist_bytes)
            
    except Exception as e:
        print(f"Error converting email {idx} to EMLX: {e}")