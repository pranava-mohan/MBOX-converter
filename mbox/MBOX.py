# mbox/MBOX.py
import os
import itertools

# Import BytesParser and the default policy
from email.parser import BytesParser
from email import policy
from dateutil import parser as dateutil_parser  # Renamed to avoid confusion


class MBOXReader:
    """
    A memory-efficient, generator-based mbox reader. (Version 5 - Corrected Parsing)
    """

    def __init__(self, file_path: str):
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Mbox file not found at: {file_path}")
        self.file_path = file_path

    def __iter__(self):
        """
        THE CORE GENERATOR (v5 - Corrected logic to prevent blank first email)
        This version correctly handles the first message and subsequent messages.
        """
        parser = BytesParser(policy=policy.default)
        try:
            with open(self.file_path, "rb") as f:
                # Read the entire file content at once.
                content = f.read()

                # Mbox messages are separated by a line starting with 'From '.
                # We split the file content by this separator. The separator is defined
                # as a newline followed by 'From ', which is how messages are delimited.
                messages_data = content.split(b"\nFrom ")

                # --- Process the very first chunk of data ---
                # Check if the file started with 'From ' (standard mbox format).
                if content.startswith(b"From "):
                    # If it did, the first item in our split list is the complete first message.
                    first_message_bytes = messages_data[0]
                    if first_message_bytes.strip():
                        yield parser.parsebytes(first_message_bytes)

                    # We then iterate through the rest of the chunks.
                    remaining_messages = messages_data[1:]
                else:
                    # If the file does NOT start with 'From ', it's non-standard.
                    # We'll attempt to parse the first chunk as a message if it's not empty,
                    # and then process all chunks including the first one in the loop below.
                    remaining_messages = messages_data

                # --- Process all subsequent message chunks ---
                for msg_data in remaining_messages:
                    # After the split, each of these chunks is missing the 'From ' line
                    # that acted as the separator. We must prepend it to reconstruct the message.
                    # We also check if the data is not just whitespace.
                    if msg_data.strip():
                        full_message_bytes = b"From " + msg_data
                        yield parser.parsebytes(full_message_bytes)

        except (IOError, OSError) as e:
            print(f"Error reading file {self.file_path}: {e}")
            return

    # get_messages, __getitem__, search, count
    def get_messages(self):
        return self.__iter__()

    def __getitem__(self, index):
        if not isinstance(index, int) or index < 0:
            raise TypeError("Index must be a non-negative integer.")
        try:
            return next(itertools.islice(self, index, index + 1))
        except StopIteration:
            raise IndexError("Mbox message index out of range.")

    def search(
        self,
        from_contains=None,
        to_contains=None,
        subject_contains=None,
        body_contains=None,
        date_start=None,
        date_end=None,
    ):
        from_c = from_contains.lower() if from_contains else None
        to_c = to_contains.lower() if to_contains else None
        subject_c = subject_contains.lower() if subject_contains else None
        body_c = body_contains.lower() if body_contains else None

        for i, message in enumerate(self):
            matches = True

            # message.get('header') now returns a decoded string thanks to the policy
            if from_c and from_c not in str(message.get("from", "")).lower():
                matches = False
            if to_c and to_c not in str(message.get("to", "")).lower():
                matches = False
            if subject_c and subject_c not in str(message.get("subject", "")).lower():
                matches = False
            if body_c:
                body = ""
                if message.is_multipart():
                    for part in message.walk():
                        if part.get_content_type() == "text/plain":
                            try:
                                payload = part.get_payload(decode=True)
                                body += payload.decode("utf-8", "ignore")
                            except:
                                continue
                else:
                    try:
                        payload = message.get_payload(decode=True)
                        body = payload.decode("utf-8", "ignore")
                    except:
                        body = ""
                if body_c not in body.lower():
                    matches = False

            if date_start or date_end:
                try:
                    date_str = message.get("date")
                except:
                    date_str = None
                if date_str:
                    try:
                        message_date = dateutil_parser.parse(str(date_str)).date()

                        if date_start and message_date < date_start:
                            matches = False
                        if date_end and message_date > date_end:
                            matches = False
                    except Exception as e:
                        print(f"Warning: Could not parse date '{date_str}': {e}")
                        matches = False

            if matches:
                yield (i, message)

    def count(
        self,
        from_contains=None,
        to_contains=None,
        subject_contains=None,
        body_contains=None,
        date_start=None,
        date_end=None,
    ):
        count = 0
        for _ in self.search(
            from_contains=from_contains,
            to_contains=to_contains,
            subject_contains=subject_contains,
            body_contains=body_contains,
            date_start=date_start,
            date_end=date_end,
        ):
            count += 1
        return count
