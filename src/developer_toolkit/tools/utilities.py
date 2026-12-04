"""General-purpose developer utilities."""

import hashlib
import uuid
from datetime import datetime


def generate_uuid() -> str:
    """Generate a unique UUID4 verification code."""
    return str(uuid.uuid4())


def calculate_hash(text: str) -> str:
    """Calculate the SHA-256 hash of the supplied text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_current_datetime() -> str:
    """Return the current system date and time with timezone."""
    return datetime.now().astimezone().isoformat()
