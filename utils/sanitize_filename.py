# utils/sanitize_filename.py
import re

def sanitize_filename(name):
    """
    Sanitizes a string to be used as a valid filename.
    1. Removes characters illegal in Windows/Linux/macOS file systems.
    2. Removes all non-ASCII characters to prevent UnicodeEncodeError on some systems.
    3. Ensures the resulting filename is not empty.
    """
    # First, remove characters that are illegal in any file system
    s = re.sub(r'[\\/*?:"<>|]', "_", name)
    
    # Next, remove any non-ASCII characters to prevent encoding errors.
    # We do this by encoding the string to ASCII bytes, ignoring any characters
    # that can't be represented, and then decoding it back to a string.
    s = s.encode('ascii', 'ignore').decode('ascii')

    # Finally, remove leading/trailing whitespace and ensure the name is not empty.
    # If the subject was only non-ASCII characters (e.g., "你好"), the string
    # might become empty. We provide a fallback name in that case.
    s = s.strip()
    if not s:
        return "sanitized_email"
        
    return s