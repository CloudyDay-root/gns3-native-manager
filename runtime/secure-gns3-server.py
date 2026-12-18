#!/gns3/venv/bin/python

import logging
from credential_redaction import redact
from gns3server import logger

original_init_logger = logger.init_logger

class RedactingFormatter(logging.Formatter):
    def __init__(self, original):
        super().__init__()
        self.original = original

    def format(self, record):
        return redact(self.original.format(record))

def secure_init_logger(*args, **kwargs):
    handler = original_init_logger(*args, **kwargs)

    original_formatter = (
        handler.formatter or logging.Formatter()
    )

    handler.setFormatter(
        RedactingFormatter(original_formatter)
    )

    return handler

logger.init_logger = secure_init_logger

if __name__ == "__main__":
    from gns3server.main import main
    main()
