"""
Shared runtime configuration for MailPhish.

`BASE_URL` is the public origin participants reach (used to build each
recipient's tracking link, f"{BASE_URL}/c/{token}"). It lived in main.py; it is
here so routers can import it without a circular import through main.
"""

import os
from urllib.parse import urlsplit

# Path of the educational debrief page a click is redirected to.
DEMO_PATH = "/exercise/demo"


def read_base_url() -> str:
    """Validates BASE_URL as a bare HTTP(S) origin (no path, no credentials)."""
    value = os.environ.get("BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")
    try:
        url = urlsplit(value)
        valid_port = url.port is None or 0 < url.port <= 65535
    except ValueError as error:
        raise ValueError("BASE_URL must be an HTTP or HTTPS origin.") from error

    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or not valid_port
        or url.username is not None
        or url.path
        or any(character.isspace() or character in "?#\\" for character in value)
    ):
        raise ValueError(
            "BASE_URL must be an HTTP or HTTPS origin without a path or credentials."
        )
    return value


BASE_URL = read_base_url()
