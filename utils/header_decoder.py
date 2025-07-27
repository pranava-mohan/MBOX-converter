# utils/header_decoder.py
from email.header import decode_header, make_header

def decode_email_header(header_string):
    """
    Decodes an email header into a clean Unicode string.
    """
    if header_string is None:
        return ""
        
    # The make_header function handles all the complexity of decoding
    # different charsets and combining parts of the header.
    decoded_header = make_header(decode_header(header_string))
    
    # The result of make_header is a Header object; converting it to a string
    # gives us the final, clean Unicode text.
    return str(decoded_header)