"""Keep the Brevo inbound webhook's path secret out of every log line."""
import logging
import re

_INBOUND_PATH = re.compile(r'/support/inbound/[^/?#\s"]*')
REDACTED = '/support/inbound/[redacted]'


def redact(text):
    return _INBOUND_PATH.sub(REDACTED, text) if isinstance(text, str) else text


class RedactInboundSecret(logging.Filter):
    def filter(self, record):
        try:
            message = record.getMessage()
        except Exception:
            return True
        if '/support/inbound/' in message:
            record.msg = redact(message)
            record.args = None
        return True
