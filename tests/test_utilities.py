"""Tests for general-purpose developer utilities."""

import uuid
from datetime import datetime

from developer_toolkit.tools.utilities import (
    calculate_hash,
    generate_uuid,
    get_current_datetime,
)


def test_generate_uuid():
    result = uuid.UUID(generate_uuid())
    assert result.version == 4


def test_uuid_uniqueness():
    results = {generate_uuid() for _ in range(100)}
    assert len(results) == 100


def test_calculate_hash():
    assert calculate_hash("OpenJarvis") == (
        "9a6858ce5d308f6fc85d43a71297fc26e"
        "46e92d094ee1abe63687e11dc8b664a"
    )


def test_empty_hash():
    assert calculate_hash("") == (
        "e3b0c44298fc1c149afbf4c8996fb924"
        "27ae41e4649b934ca495991b7852b855"
    )


def test_current_datetime():
    result = datetime.fromisoformat(get_current_datetime())
    assert result.tzinfo is not None
