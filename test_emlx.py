import mailbox
import plistlib
import tempfile
import unittest
from email import policy
from pathlib import Path
from unittest.mock import patch

from converters.emlx import convert_mbox_to_emlx


class EmlxDateTest(unittest.TestCase):
    def test_sent_timestamp(self):
        cases = [
            ("Sat, 01 Jan 2000 09:00:00 +0900", 946684800),
            ("Fri, 31 Dec 1999 19:00:00 -0500", 946684800),
            ("Sat, 01 Jan 2000 00:00:00 -0000", 946684800),
            ("not a date", 1234567890),
            (None, 1234567890),
        ]
        for date, expected in cases:
            with self.subTest(date=date), tempfile.TemporaryDirectory() as folder:
                msg = mailbox.mboxMessage()
                msg["Subject"] = "Archive"
                if date:
                    msg["Date"] = date
                msg.set_payload("Message body")
                with patch("converters.emlx.time.time", return_value=1234567890):
                    convert_mbox_to_emlx(msg, folder, 1)
                data = (Path(folder) / "1.emlx").read_bytes()
                length, content = data.split(b" ", 1)
                offset = int(length)
                self.assertEqual(content[:offset], msg.as_bytes(policy=policy.default))
                metadata = plistlib.loads(content[offset:])
                self.assertEqual(metadata["date-sent"], expected)
