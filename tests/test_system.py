"""Tests for system information tools."""

import json
import os
import platform

from developer_toolkit.tools.system import get_system_info


def test_system_info_valid_json():
    result = json.loads(get_system_info())
    assert isinstance(result, dict)


def test_system_info_required_fields():
    result = json.loads(get_system_info())

    required_fields = {
        "hostname",
        "os",
        "kernel",
        "architecture",
        "logical_cpu_count",
        "python_version",
    }

    assert required_fields.issubset(result.keys())


def test_system_info_accuracy():
    result = json.loads(get_system_info())

    assert result["hostname"] == platform.node()
    assert result["os"] == platform.system()
    assert result["kernel"] == platform.release()
    assert result["architecture"] == platform.machine()
    assert result["logical_cpu_count"] == os.cpu_count()
    assert result["python_version"] == platform.python_version()
