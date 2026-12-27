"""Tests for effective tool-set validation."""

from pathlib import Path

import pytest

from benchmarks.agent.telemetry import IsolatedEnvironment
from benchmarks.agent.tool_probe import (
    LIMITATION,
    ToolProbeError,
    schema_digest,
    validate_probe,
)

TOOLS = ("search_code", "extract_source")


@pytest.fixture
def environment(tmp_path):
    return IsolatedEnvironment(
        home=tmp_path,
        config_path=tmp_path / "config.toml",
        telemetry_path=tmp_path / "telemetry.db",
        traces_path=tmp_path / "traces.db",
        mcp_config_path=tmp_path / "developer-toolkit-mcp.json",
        event_log_path=tmp_path / "tool-events.jsonl",
        tools=TOOLS,
        max_turns=10,
    )


def tool(name):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": f"{name} description",
            "parameters": {"type": "object", "properties": {}},
        },
    }


def raw_probe(environment, names=TOOLS, **config):
    effective = {
        "config_dir": str(environment.home),
        "skills_enabled": False,
        "agent_max_turns": 10,
        "telemetry_enabled": True,
        "telemetry_db_path": str(environment.telemetry_path),
        "traces_enabled": True,
        "traces_db_path": str(environment.traces_path),
        "mcp_enabled": True,
        "mcp_servers": "developer-toolkit-mcp.json",
        **config,
    }
    return {
        "registry_tools": [],
        "openai_tools": [tool(name) for name in names],
        "effective_config": effective,
    }


def test_valid_probe(environment):
    raw = raw_probe(environment)

    result = validate_probe(raw, environment)

    assert result.tools == TOOLS
    assert result.schema_sha256 == schema_digest(raw["openai_tools"])
    assert result.to_dict()["limitation"] == LIMITATION
    assert [item["function"]["name"] for item in result.openai_tools] == list(TOOLS)


def test_schema_digest_changes_with_description(environment):
    raw = raw_probe(environment)
    changed = raw_probe(environment)
    changed["openai_tools"][0]["function"]["description"] = "different"

    assert schema_digest(raw["openai_tools"]) != schema_digest(changed["openai_tools"])


@pytest.mark.parametrize(
    ("names", "message"),
    [
        (("search_code",), "missing tools"),
        ((*TOOLS, "shell_exec"), "unexpected tools"),
        ((*TOOLS, "search_code"), "duplicate"),
    ],
)
def test_tool_set_mismatch(environment, names, message):
    with pytest.raises(ToolProbeError, match=message):
        validate_probe(raw_probe(environment, names), environment)


def test_registry_shadowing_rejected(environment):
    raw = raw_probe(environment)
    raw["registry_tools"] = ["search_code"]

    with pytest.raises(ToolProbeError, match="registry"):
        validate_probe(raw, environment)


@pytest.mark.parametrize(
    "config",
    [
        {"skills_enabled": True},
        {"agent_max_turns": 20},
        {"telemetry_db_path": "/elsewhere/telemetry.db"},
        {"traces_db_path": "/elsewhere/traces.db"},
        {"mcp_servers": "/home/user/.openjarvis/developer-toolkit-mcp.json"},
        {"config_dir": str(Path.home() / ".openjarvis")},
    ],
)
def test_effective_config_mismatch(environment, config):
    with pytest.raises(ToolProbeError):
        validate_probe(raw_probe(environment, **config), environment)


def test_malformed_probe(environment):
    with pytest.raises(ToolProbeError, match="Malformed"):
        validate_probe({"openai_tools": [{}]}, environment)


def test_declared_native_registry_tools_are_accepted(environment):
    raw = raw_probe(environment)
    raw["registry_tools"] = ["extract_source"]

    result = validate_probe(raw, environment, native_tools=("extract_source",))

    assert result.tools == TOOLS


def test_undeclared_registry_tool_still_rejected(environment):
    raw = raw_probe(environment)
    raw["registry_tools"] = ["extract_source", "search_code"]

    with pytest.raises(ToolProbeError, match="shadow"):
        validate_probe(raw, environment, native_tools=("extract_source",))


def test_declared_native_tool_must_come_from_registry(environment):
    with pytest.raises(ToolProbeError, match="not from the registry"):
        validate_probe(
            raw_probe(environment), environment, native_tools=("search_code",)
        )
