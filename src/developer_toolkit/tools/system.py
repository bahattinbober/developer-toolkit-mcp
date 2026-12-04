"""Local system information tools."""

import json
import os
import platform


def get_system_info() -> str:
    """Return local operating system and CPU information."""
    return json.dumps(
        {
            "hostname": platform.node(),
            "os": platform.system(),
            "kernel": platform.release(),
            "architecture": platform.machine(),
            "logical_cpu_count": os.cpu_count(),
            "python_version": platform.python_version(),
        },
        indent=2,
    )
