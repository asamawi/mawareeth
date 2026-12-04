"""Gunicorn access-log atoms with the inbound webhook's path secret redacted."""
from gunicorn.glogging import Logger

from mawareeth.log_redaction import redact


class RedactingLogger(Logger):
    def atoms(self, resp, req, environ, request_time):
        atoms = super().atoms(resp, req, environ, request_time)
        for key in ('r', 'U', 'f'):
            if key in atoms:
                atoms[key] = redact(atoms[key])
        return atoms
