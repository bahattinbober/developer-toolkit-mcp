# Security policy

## Supported versions

Only the latest release candidate on the default branch receives fixes.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through the repository's
GitHub security advisory form ("Report a vulnerability" on the Security tab)
rather than a public issue. Include the affected commit, the tool call or
configuration that triggers the problem and its impact (for example, reading
a file outside the workspace). Do not include private source code.

## Scope

In scope: workspace escape (path traversal, symlinks), disclosure of excluded
or sensitive files, unbounded resource use from a tool call, unsafe handling
of cache or log files, and any code execution.

Out of scope: prompt-injection content inside the repository you chose to
expose (the server returns it as untrusted data by design), and the behaviour
of MCP clients or models.

The security model and its residual risks are described in
[docs/SECURITY.md](docs/SECURITY.md).
