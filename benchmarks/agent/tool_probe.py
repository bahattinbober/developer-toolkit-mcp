"""Verify the tools an isolated OpenJarvis agent run would receive."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from benchmarks.agent.runner import EVENT_LOG_ENV, run_process
from benchmarks.agent.telemetry import MCP_CONFIG_NAME, IsolatedEnvironment

PROBE_SCRIPT = Path(__file__).resolve().with_name("openjarvis_probe.py")

LIMITATION = (
    "The probe reconstructs OpenJarvis's tool loading path with its own "
    "functions; it does not intercept the request sent to the model."
)


class ToolProbeError(RuntimeError):
    """The effective tool set or configuration does not match the request."""


@dataclass(frozen=True)
class ToolProbeResult:
    tools: tuple[str, ...]
    openai_tools: list[dict[str, Any]]
    effective_config: dict[str, Any]
    schema_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "tools": list(self.tools),
            "schema_sha256": self.schema_sha256,
            "openai_tools": self.openai_tools,
            "effective_config": self.effective_config,
            "limitation": LIMITATION,
        }


def schema_digest(openai_tools: list[dict[str, Any]]) -> str:
    canonical = json.dumps(openai_tools, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_probe(
    raw: dict[str, Any],
    environment: IsolatedEnvironment,
    *,
    native_tools: tuple[str, ...] = (),
) -> ToolProbeResult:
    """Validate the probe output.

    ``native_tools`` names OpenJarvis registry tools that the experiment
    requests on purpose (native baseline); they must come from the registry.
    Any other registry tool is still reported as shadowing an MCP tool.
    """
    errors: list[str] = []

    try:
        openai_tools = raw["openai_tools"]
        names = [item["function"]["name"] for item in openai_tools]
        effective = raw["effective_config"]
        registry = raw["registry_tools"]
    except (KeyError, TypeError) as exc:
        raise ToolProbeError(f"Malformed probe output: {exc!r}") from exc

    expected = set(environment.tools)

    if len(names) != len(set(names)):
        errors.append(f"duplicate tool names: {sorted(names)}")

    if missing := sorted(expected - set(names)):
        errors.append(f"missing tools: {missing}")

    if unexpected := sorted(set(names) - expected):
        errors.append(f"unexpected tools: {unexpected}")

    if shadowing := sorted(set(registry) - set(native_tools)):
        errors.append(f"OpenJarvis registry tools shadow MCP tools: {shadowing}")

    if not_native := sorted(set(native_tools) - set(registry)):
        errors.append(f"requested native tools not from the registry: {not_native}")

    checks = {
        "skills_enabled": False,
        "agent_max_turns": environment.max_turns,
        "telemetry_enabled": True,
        "telemetry_db_path": str(environment.telemetry_path),
        "traces_enabled": True,
        "traces_db_path": str(environment.traces_path),
        "mcp_enabled": True,
        "mcp_servers": MCP_CONFIG_NAME,
    }

    for key, value in checks.items():
        if effective.get(key) != value:
            errors.append(f"{key}={effective.get(key)!r}, expected {value!r}")

    config_dir = effective.get("config_dir")

    if not config_dir or Path(config_dir).resolve() != environment.home.resolve():
        errors.append(f"config_dir={config_dir!r} is not the isolated home")

    if errors:
        raise ToolProbeError("; ".join(errors))

    ordered = {item["function"]["name"]: item for item in openai_tools}

    return ToolProbeResult(
        tools=tuple(names),
        openai_tools=[ordered[name] for name in names],
        effective_config=effective,
        schema_sha256=schema_digest(openai_tools),
    )


def probe_tools(
    openjarvis_root: Path,
    environment: IsolatedEnvironment,
    *,
    timeout: float = 120,
    native_tools: tuple[str, ...] = (),
) -> ToolProbeResult:
    """Run the probe inside OpenJarvis's environment and validate it."""
    output = environment.home / "tool-probe.json"

    command = [
        "uv",
        "run",
        "--no-sync",
        "python",
        "-I",
        str(PROBE_SCRIPT),
        ",".join(environment.tools),
        str(output),
    ]

    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop(EVENT_LOG_ENV, None)
    env.update(environment.probe_environment())

    try:
        completed = run_process(
            command,
            cwd=openjarvis_root,
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolProbeError("Tool probe timed out") from exc
    except OSError as exc:
        raise ToolProbeError(f"Could not launch tool probe: {exc}") from exc

    if completed.returncode != 0:
        raise ToolProbeError(
            f"Tool probe failed ({completed.returncode}): {completed.stderr[-2000:]}"
        )

    try:
        raw = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ToolProbeError(f"Tool probe produced no valid output: {exc}") from exc

    return validate_probe(raw, environment, native_tools=native_tools)
