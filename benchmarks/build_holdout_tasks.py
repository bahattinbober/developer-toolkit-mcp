"""Build the Stage 31 final held-out task file from anchor-based specs.

Line ranges are computed from anchor strings in the pinned source, never
typed by hand: each evidence range starts at the first line containing
``start`` (searched from the line containing ``within``, if given) and ends
at the first following line containing ``end``. Run once to (re)generate the
file before freezing; after freezing the file must not change.

    PYTHONPATH=src:benchmarks uv run python benchmarks/build_holdout_tasks.py \
        --output benchmarks/grounded_tasks_holdout_stage31.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

REPOS = {
    "openjarvis": (
        "~/AI/OpenJarvis",
        "70643a080198bac69313ba14b8c02759a6ba1918",
    ),
    "celery": ("~/AI/celery", "3f4d8d795ad128bd7430cc5dc174a802cded425c"),
    "mcp_sdk": (
        "~/AI/corpora/mcp-python-sdk-1.30.0",
        "d4b987a43320f593821d8d49471547f49d4fbc91",
    ),
}


def ev(eid, file, start, end, anchors, within=None):
    return {
        "id": eid,
        "file": file,
        "start": start,
        "end": end,
        "anchors": anchors,
        "within": within,
    }


def claim(cid, text, evidence):
    return {"id": cid, "claim": text, "evidence": evidence}


def sym(file, name):
    return {"file": file, "qualified_name": name}


TASKS = [
    # ------------------------------------------------------------------ MCP SDK
    {
        "id": "ho_mcp_exact_send_request_timeout",
        "repository": "mcp_sdk",
        "category": "exact_symbol_lookup",
        "secondary_categories": ["error_handling_security"],
        "difficulty": "easy",
        "query": "What does BaseSession.send_request do when no response arrives "
        "in time, and how is a JSON-RPC error response turned into an exception?",
        "required_symbols": [sym("mcp/shared/session.py", "BaseSession.send_request")],
        "evidence": [
            ev(
                "e1",
                "mcp/shared/session.py",
                "# request read timeout takes precedence",
                "raise McpError(",
                ["request read timeout takes precedence", "anyio.fail_after(timeout)"],
                within="async def send_request(",
            ),
            ev(
                "e2",
                "mcp/shared/session.py",
                "if isinstance(response_or_error, JSONRPCError):",
                "await response_stream_reader.aclose()",
                ["raise McpError(response_or_error.error)", "self._response_streams.pop(request_id, None)"],
            ),
        ],
        "required_claims": [
            claim("c1", "A per-request read timeout takes precedence over the session read timeout; on expiry anyio.fail_after raises TimeoutError which is converted to McpError with code REQUEST_TIMEOUT.", ["e1"]),
            claim("c2", "A JSONRPCError response is raised as McpError(error); otherwise the result is validated into result_type.", ["e2"]),
            claim("c3", "The response stream and progress callback are always removed and the streams closed in finally.", ["e2"]),
        ],
    },
    {
        "id": "ho_mcp_security_dns_rebinding",
        "repository": "mcp_sdk",
        "category": "error_handling_security",
        "secondary_categories": ["configuration_runtime"],
        "difficulty": "medium",
        "query": "How do the HTTP server transports protect against DNS rebinding "
        "and oversized request bodies, and which status codes are returned?",
        "required_symbols": [
            sym("mcp/server/transport_security.py", "TransportSecurityMiddleware.validate_request"),
            sym("mcp/server/transport_security.py", "RequestBodyLimitMiddleware.__call__"),
        ],
        "evidence": [
            ev(
                "e1",
                "mcp/server/transport_security.py",
                "async def validate_request(",
                "return None  # pragma: no cover",
                ["Invalid Content-Type header", "enable_dns_rebinding_protection", "status_code=421", "status_code=403"],
            ),
            ev(
                "e2",
                "mcp/server/transport_security.py",
                'content_length = headers.get("content-length")',
                "received_body.extend(body)",
                ["status_code=413", "self.max_body_size"],
            ),
        ],
        "required_claims": [
            claim("c1", "POST requests always need a valid Content-Type (400 otherwise); Host and Origin are only checked when DNS rebinding protection is enabled, returning 421 for a bad Host and 403 for a bad Origin.", ["e1"]),
            claim("c2", "The body limit rejects with 413 both when Content-Length declares too much and when the streamed body exceeds max_body_size.", ["e2"]),
        ],
    },
    {
        "id": "ho_mcp_cross_tool_output_validation",
        "repository": "mcp_sdk",
        "category": "cross_module_trace",
        "secondary_categories": [],
        "difficulty": "medium",
        "query": "When the client calls a tool, how does it check the structured "
        "result against the tool's output schema, and where does that schema come from?",
        "required_symbols": [
            sym("mcp/client/session.py", "ClientSession.call_tool"),
            sym("mcp/client/session.py", "ClientSession._validate_tool_result"),
        ],
        "evidence": [
            ev(
                "e1",
                "mcp/client/session.py",
                "result = await self.send_request(",
                "return result",
                ["types.CallToolRequest(", "await self._validate_tool_result(name, result)"],
                within="async def call_tool(",
            ),
            ev(
                "e2",
                "mcp/client/session.py",
                "async def _validate_tool_result(",
                "raise RuntimeError(f\"Invalid structured content",
                ["await self.list_tools()", "did not return structured content", "validate(result.structuredContent, output_schema"],
            ),
            ev(
                "e3",
                "mcp/client/session.py",
                "# Cache tool output schemas for future validation",
                "self._tool_output_schemas[tool.name] = tool.outputSchema",
                ["self._tool_output_schemas[tool.name] = tool.outputSchema"],
            ),
        ],
        "required_claims": [
            claim("c1", "call_tool validates the result only when isError is false.", ["e1"]),
            claim("c2", "On a cache miss the client refreshes schemas by calling list_tools; with a schema it requires structuredContent and validates it with jsonschema, raising RuntimeError on failure.", ["e2"]),
            claim("c3", "list_tools caches each tool's outputSchema without clearing the cache (pagination).", ["e3"]),
        ],
    },
    {
        "id": "ho_mcp_nl_subprocess_shutdown",
        "repository": "mcp_sdk",
        "category": "natural_language_discovery",
        "secondary_categories": ["error_handling_security"],
        "difficulty": "medium",
        "query": "When a client that launched a local server process disconnects, "
        "how is that process shut down if it does not exit by itself?",
        "required_symbols": [
            sym("mcp/client/stdio/__init__.py", "stdio_client"),
            sym("mcp/os/posix/utilities.py", "terminate_posix_process_tree"),
        ],
        "evidence": [
            ev(
                "e1",
                "mcp/client/stdio/__init__.py",
                "# MCP spec: stdio shutdown sequence",
                "await _terminate_process_tree(process)",
                ["await process.stdin.aclose()", "anyio.fail_after(PROCESS_TERMINATION_TIMEOUT)"],
            ),
            ev(
                "e2",
                "mcp/os/posix/utilities.py",
                "pgid = os.getpgid(pid)",
                "os.killpg(pgid, signal.SIGKILL)",
                ["os.killpg(pgid, signal.SIGTERM)", "os.killpg(pgid, 0)"],
            ),
        ],
        "required_claims": [
            claim("c1", "The client first closes the server's stdin and waits up to PROCESS_TERMINATION_TIMEOUT (2 s) for it to exit.", ["e1"]),
            claim("c2", "If it is still running, the whole process group gets SIGTERM, is polled, and gets SIGKILL after the timeout.", ["e2"]),
        ],
    },
    {
        "id": "ho_mcp_config_session_limit",
        "repository": "mcp_sdk",
        "category": "configuration_runtime",
        "secondary_categories": ["error_handling_security"],
        "difficulty": "medium",
        "query": "In stateful streamable HTTP mode, what happens when the maximum "
        "number of sessions is reached, and who may reuse an existing session id?",
        "required_symbols": [
            sym("mcp/server/streamable_http_manager.py", "StreamableHTTPSessionManager._handle_stateful_request"),
            sym("mcp/server/streamable_http_manager.py", "StreamableHTTPSessionManager._admit_session"),
        ],
        "evidence": [
            ev(
                "e1",
                "mcp/server/streamable_http_manager.py",
                "# Existing session case",
                'await _error_response("Session not found", 404)(scope, receive, send)',
                ["credential does not match the one that created the session"],
                within="async def _handle_stateful_request(",
            ),
            ev(
                "e2",
                "mcp/server/streamable_http_manager.py",
                "if request_mcp_session_id is None:",
                "# Unknown or expired session ID",
                ['"Too many open sessions", 503'],
                within="async def _handle_stateful_request(",
            ),
            ev(
                "e3",
                "mcp/server/streamable_http_manager.py",
                "def _admit_session(",
                "self._server_instances[session_id] = http_transport",
                ["len(self._server_instances) >= self.max_sessions", "self._session_owners[session_id] = requestor"],
            ),
        ],
        "required_claims": [
            claim("c1", "A request carrying a known session id from a different credential than the creator is answered with 404 as if the session did not exist.", ["e1"]),
            claim("c2", "A new-session request at the max_sessions limit gets 503 'Too many open sessions'; admission happens under a lock.", ["e2", "e3"]),
            claim("c3", "Admitted sessions get a uuid4 id and the requestor is recorded as owner.", ["e3"]),
        ],
    },
    {
        "id": "ho_mcp_similar_tool_definition_cache",
        "repository": "mcp_sdk",
        "category": "similar_implementations",
        "secondary_categories": [],
        "difficulty": "hard",
        "query": "Both the client and the low-level server look up tool definitions "
        "to validate tool calls. How does each side fill its cache when a tool "
        "is missing, and what happens if the tool is still unknown?",
        "required_symbols": [
            sym("mcp/server/lowlevel/server.py", "Server._get_cached_tool_definition"),
            sym("mcp/client/session.py", "ClientSession._validate_tool_result"),
        ],
        "evidence": [
            ev(
                "e1",
                "mcp/server/lowlevel/server.py",
                "async def _get_cached_tool_definition(",
                "return tool",
                ["await self.request_handlers[types.ListToolsRequest](None)", "no validation will be performed"],
            ),
            ev(
                "e2",
                "mcp/client/session.py",
                "if name not in self._tool_output_schemas:",
                "cannot validate any structured content",
                ["await self.list_tools()"],
                within="async def _validate_tool_result(",
            ),
        ],
        "required_claims": [
            claim("c1", "The server calls its own registered ListTools handler on a cache miss; if the tool is still missing it logs a warning and skips validation.", ["e1"]),
            claim("c2", "The client calls list_tools on a miss; if the tool is still unlisted it logs a warning and cannot validate structured content.", ["e2"]),
        ],
    },
    {
        "id": "ho_mcp_large_call_tool_handler",
        "repository": "mcp_sdk",
        "category": "large_function",
        "secondary_categories": ["error_handling_security"],
        "difficulty": "hard",
        "query": "In the low-level server, how does the call_tool decorator turn a "
        "tool function's return value into a CallToolResult, and when does it "
        "return an error result instead?",
        "required_symbols": [sym("mcp/server/lowlevel/server.py", "Server.call_tool")],
        "evidence": [
            ev(
                "e1",
                "mcp/server/lowlevel/server.py",
                "# input validation",
                'return self._make_error_result(f"Input validation error',
                ["jsonschema.validate(instance=arguments, schema=tool.inputSchema)"],
                within="def call_tool(",
            ),
            ev(
                "e2",
                "mcp/server/lowlevel/server.py",
                "# output normalization",
                'return self._make_error_result(f"Unexpected return type',
                ["isinstance(results, tuple) and len(results) == 2", "json.dumps(results, indent=2)"],
                within="def call_tool(",
            ),
            ev(
                "e3",
                "mcp/server/lowlevel/server.py",
                "# output validation",
                "return self._make_error_result(str(e))",
                ["outputSchema defined but no structured output returned", "UrlElicitationRequiredError"],
                within="def call_tool(",
            ),
        ],
        "required_claims": [
            claim("c1", "Arguments are validated against inputSchema when validate_input is true; failures become an error result.", ["e1"]),
            claim("c2", "A 2-tuple is (unstructured, structured), a dict is structured content also serialized as JSON text, an iterable is unstructured; CallToolResult/CreateTaskResult pass through.", ["e2"]),
            claim("c3", "With an outputSchema, missing or invalid structured content yields an error result; other exceptions become error results except UrlElicitationRequiredError, which is re-raised.", ["e3"]),
        ],
    },
    {
        "id": "ho_mcp_event_client_request_dispatch",
        "repository": "mcp_sdk",
        "category": "cross_module_trace",
        "secondary_categories": ["natural_language_discovery"],
        "difficulty": "medium",
        "query": "How does the client handle requests sent by the server, such as "
        "asking the client to sample from an LLM or to list its roots?",
        "required_symbols": [sym("mcp/client/session.py", "ClientSession._received_request")],
        "evidence": [
            ev(
                "e1",
                "mcp/client/session.py",
                "# Delegate to experimental task handler if applicable",
                "await responder.respond(client_response)",
                ["self._task_handlers.handles_request(responder.request)", "self._sampling_callback(ctx, params)"],
                within="async def _received_request(",
            ),
            ev(
                "e2",
                "mcp/client/session.py",
                "case types.ListRootsRequest():",
                "return await responder.respond(types.ClientResult(root=types.EmptyResult()))",
                ["self._list_roots_callback(ctx)"],
                within="async def _received_request(",
            ),
        ],
        "required_claims": [
            claim("c1", "Task-augmented requests are delegated to the experimental task handlers first.", ["e1"]),
            claim("c2", "CreateMessageRequest goes to the sampling callback (or task-augmented sampling), ElicitRequest to the elicitation callback, and the response is validated as ClientResponse and sent via responder.respond.", ["e1"]),
            claim("c3", "ListRootsRequest uses the list-roots callback and PingRequest returns an EmptyResult.", ["e2"]),
        ],
    },
    # --------------------------------------------------------------- OpenJarvis
    {
        "id": "ho_oj_large_parallel_tool_calls",
        "repository": "openjarvis",
        "category": "large_function",
        "secondary_categories": ["cross_module_trace"],
        "difficulty": "hard",
        "query": "When the orchestrator agent receives several tool calls in one "
        "turn and parallel tools are enabled, how are governance checks, "
        "execution and the order of tool results handled?",
        "required_symbols": [
            sym("src/openjarvis/agents/orchestrator.py", "OrchestratorAgent._run_function_calling"),
        ],
        "evidence": [
            ev(
                "e1",
                "src/openjarvis/agents/orchestrator.py",
                "if self._parallel_tools and len(tool_calls) > 1:",
                "results_map[id(tc_orig)] = future.result()",
                ["Evaluate them in request", "denial = self._check_tool_allowed(tc)", "ThreadPoolExecutor("],
            ),
            ev(
                "e2",
                "src/openjarvis/agents/orchestrator.py",
                "# Append results in original order",
                "name=tc.name,",
                ["for tc in tool_calls:", "_, tool_result = results_map[id(tc)]"],
            ),
        ],
        "required_claims": [
            claim("c1", "Governance checks run sequentially in request order before any parallel execution; denied calls get their denial result.", ["e1"]),
            claim("c2", "Approved calls run in a ThreadPoolExecutor, each still subject to the loop guard.", ["e1"]),
            claim("c3", "Results are appended to the conversation in the original tool-call order.", ["e2"]),
        ],
    },
    {
        "id": "ho_oj_security_governance_fail_closed",
        "repository": "openjarvis",
        "category": "error_handling_security",
        "secondary_categories": [],
        "difficulty": "easy",
        "query": "How does the orchestrator apply a before-tool-call policy hook, and "
        "what happens if the hook raises or returns something other than True?",
        "required_symbols": [
            sym("src/openjarvis/agents/orchestrator.py", "OrchestratorAgent._check_tool_allowed"),
            sym("src/openjarvis/agents/orchestrator.py", "OrchestratorAgent._governance_denial"),
        ],
        "evidence": [
            ev(
                "e1",
                "src/openjarvis/agents/orchestrator.py",
                "def _governance_denial(",
                "success=False,",
                ["was not approved"],
            ),
            ev(
                "e2",
                "src/openjarvis/agents/orchestrator.py",
                "def _check_tool_allowed(",
                'return self._governance_denial(tc.name, "policy denied the call")',
                ["if allowed is True:", '"governance check failed"', '"invalid tool arguments"'],
            ),
        ],
        "required_claims": [
            claim("c1", "Without a hook every call is allowed; only a literal True allows execution.", ["e2"]),
            claim("c2", "Invalid JSON arguments, non-object arguments, hook exceptions and non-True return values all produce a denial ToolResult (fail closed).", ["e1", "e2"]),
        ],
    },
    {
        "id": "ho_oj_security_shell_limits",
        "repository": "openjarvis",
        "category": "error_handling_security",
        "secondary_categories": ["configuration_runtime"],
        "difficulty": "medium",
        "query": "How does the shell command tool limit how long a command may run "
        "and which environment variables the command sees?",
        "required_symbols": [sym("src/openjarvis/tools/shell_exec.py", "ShellExecTool.execute")],
        "evidence": [
            ev(
                "e1",
                "src/openjarvis/tools/shell_exec.py",
                "# Resolve timeout (capped at _MAX_TIMEOUT)",
                "timeout = _MAX_TIMEOUT",
                ["timeout = _DEFAULT_TIMEOUT", "if timeout < 1:"],
            ),
            ev(
                "e2",
                "src/openjarvis/tools/shell_exec.py",
                "# Build sanitised environment",
                'return ToolResult(\n',
                ["for key in _BASE_ENV_KEYS:", "env_passthrough"],
            ),
        ],
        "required_claims": [
            claim("c1", "The timeout defaults to _DEFAULT_TIMEOUT, invalid values fall back to it, and it is clamped to [1, _MAX_TIMEOUT]; a timeout returns a failed result.", ["e1"]),
            claim("c2", "The command runs with a sanitized environment containing only _BASE_ENV_KEYS plus explicitly passed-through variables.", ["e2"]),
        ],
    },
    {
        "id": "ho_oj_nl_file_read_access",
        "repository": "openjarvis",
        "category": "natural_language_discovery",
        "secondary_categories": ["error_handling_security"],
        "difficulty": "easy",
        "query": "How does the assistant decide whether it is allowed to read a file "
        "the model asks for?",
        "required_symbols": [
            sym("src/openjarvis/tools/file_read.py", "FileReadTool.execute"),
            sym("src/openjarvis/tools/file_read.py", "FileReadTool._is_path_allowed"),
        ],
        "evidence": [
            ev(
                "e1",
                "src/openjarvis/tools/file_read.py",
                "def _is_path_allowed(",
                "resolved == d or resolved.is_relative_to(d)",
                ["if not self._allowed_dirs:"],
            ),
            ev(
                "e2",
                "src/openjarvis/tools/file_read.py",
                "if not path.is_absolute() and self._allowed_dirs:",
                "is outside allowed directories",
                ["is_sensitive_file(path)", "A relative name means"],
            ),
        ],
        "required_claims": [
            claim("c1", "Relative paths are resolved inside the first allowed directory.", ["e2"]),
            claim("c2", "Sensitive files are denied, missing paths and non-files are rejected, and resolved paths outside the allowed directories are denied; with no allowed directories every path is allowed.", ["e1", "e2"]),
        ],
    },
    {
        "id": "ho_oj_config_tool_resolution_precedence",
        "repository": "openjarvis",
        "category": "configuration_runtime",
        "secondary_categories": ["cross_module_trace"],
        "difficulty": "hard",
        "query": "For a managed agent, which tool wins when the same tool name comes "
        "from the agent type, from the agent's configured tools and from an MCP "
        "server, and how is a 'browser' entry handled?",
        "required_symbols": [sym("src/openjarvis/agents/tool_resolver.py", "resolve_agent_tools")],
        "evidence": [
            ev(
                "e1",
                "src/openjarvis/agents/tool_resolver.py",
                "Resolution is stable and first-wins",
                "seen.add(name)",
                ["config[\"mcp_tools\"] = false", "if not name or name in seen:"],
                within="def resolve_agent_tools(",
            ),
            ev(
                "e2",
                "src/openjarvis/agents/tool_resolver.py",
                'names = BROWSER_SUB_TOOLS if entry == "browser" else (entry,)',
                "for tool in mcp_tool_list:",
                ["BROWSER_SUB_TOOLS", "if use_mcp:"],
            ),
        ],
        "required_claims": [
            claim("c1", "Resolution is first-wins: agent-type grants, then configured registry tools, then MCP adapters; a name already seen is skipped.", ["e1", "e2"]),
            claim("c2", "config mcp_tools = false excludes MCP adapters.", ["e1", "e2"]),
            claim("c3", "A 'browser' entry expands to the browser sub-tools.", ["e2"]),
        ],
    },
    # ------------------------------------------------------------------- Celery
    {
        "id": "ho_cel_cross_revoke_flow",
        "repository": "celery",
        "category": "cross_module_trace",
        "secondary_categories": [],
        "difficulty": "hard",
        "query": "Trace what happens when a task is revoked by id: how does the "
        "request reach the workers and how does a worker avoid executing it?",
        "required_symbols": [
            sym("celery/app/control.py", "Control.revoke"),
            sym("celery/worker/control.py", "_revoke"),
            sym("celery/worker/request.py", "Request.revoked"),
        ],
        "evidence": [
            ev(
                "e1",
                "celery/app/control.py",
                "return self.broadcast('revoke', destination=destination, arguments={",
                "}, **kwargs)",
                ["'task_id': task_id"],
                within="def revoke(self, task_id",
            ),
            ev(
                "e2",
                "celery/worker/control.py",
                "def _revoke(state, task_ids, terminate=False, signal=None, **kwargs):",
                "return task_ids",
                ["worker_state.revoked.update(task_ids)", "mark_as_revoked", "request.terminate(state.consumer.pool, signal=signum)"],
            ),
            ev(
                "e3",
                "celery/worker/request.py",
                "def revoked(self):",
                "return False",
                ["revoked_by_id = self.id in revoked_tasks", "Discarding revoked task"],
            ),
        ],
        "required_claims": [
            claim("c1", "Control.revoke broadcasts a 'revoke' control command with task_id, terminate and signal.", ["e1"]),
            claim("c2", "The worker adds the ids to its revoked set, marks them revoked in the result backend, and with terminate=True terminates matching active requests.", ["e2"]),
            claim("c3", "Before execution Request.revoked checks expiry, the revoked id set and revoked stamped headers, and discards the task.", ["e3"]),
        ],
    },
    {
        "id": "ho_cel_security_exception_to_python",
        "repository": "celery",
        "category": "error_handling_security",
        "secondary_categories": [],
        "difficulty": "medium",
        "query": "How does the result backend store a task's exception and rebuild "
        "it when reading the result, and how does it stop a stored result from "
        "calling arbitrary functions?",
        "required_symbols": [
            sym("celery/backends/base.py", "Backend.prepare_exception"),
            sym("celery/backends/base.py", "Backend.exception_to_python"),
        ],
        "evidence": [
            ev(
                "e1",
                "celery/backends/base.py",
                "def prepare_exception(self, exc, serializer=None):",
                "'exc_module': exctype.__module__}",
                ["get_pickleable_exception(exc)", "'exc_type'"],
            ),
            ev(
                "e2",
                "celery/backends/base.py",
                "exc_module = exc.get('exc_module')",
                "f\"Expected an exception class, got {fake_exc_type} with payload {exc_msg}\")",
                ["create_exception_cls(", "issubclass(cls, BaseException)", "raise SecurityError("],
                within="def exception_to_python(self, exc):",
            ),
        ],
        "required_claims": [
            claim("c1", "With pickle-capable codecs the exception itself is stored (made pickleable); otherwise a dict with exc_type, exc_message and exc_module.", ["e1"]),
            claim("c2", "On read the class is looked up in the module (qualified names supported) or recreated with create_exception_cls; a class that is not a BaseException subclass raises SecurityError.", ["e2"]),
        ],
    },
    {
        "id": "ho_cel_large_as_task_v2",
        "repository": "celery",
        "category": "large_function",
        "secondary_categories": ["configuration_runtime"],
        "difficulty": "medium",
        "query": "When a task message is built in protocol version 2, how are "
        "countdown and expires converted, and what goes into the headers "
        "versus the message body?",
        "required_symbols": [sym("celery/app/amqp.py", "AMQP.as_task_v2")],
        "evidence": [
            ev(
                "e1",
                "celery/app/amqp.py",
                "if countdown:  # convert countdown to ETA",
                "expires = expires and expires.isoformat()",
                ["now + timedelta(seconds=countdown)", "isinstance(expires, numbers.Real)"],
                within="def as_task_v2(",
            ),
            ev(
                "e2",
                "celery/app/amqp.py",
                "headers = {",
                "'chord': chord,",
                ["'timelimit': [time_limit, soft_time_limit]", "'callbacks': callbacks"],
                within="def as_task_v2(",
            ),
        ],
        "required_claims": [
            claim("c1", "countdown becomes an aware ETA (now + countdown in the app timezone); numeric expires is converted the same way; both are sent as ISO 8601 strings.", ["e1"]),
            claim("c2", "Headers carry task name, id, eta, expires, retries, timelimit, root/parent ids, arg reprs, stamps; the body is (args, kwargs, embed) with callbacks, errbacks, chain and chord.", ["e2"]),
        ],
    },
    {
        "id": "ho_cel_exact_signature_clone",
        "repository": "celery",
        "category": "exact_symbol_lookup",
        "secondary_categories": [],
        "difficulty": "easy",
        "query": "What does Signature.clone do with extra args, kwargs and options, "
        "and why does it deep-copy the options?",
        "required_symbols": [sym("celery/canvas.py", "Signature.clone")],
        "evidence": [
            ev(
                "e1",
                "celery/canvas.py",
                "args = args if args else ()",
                "return signature",
                ["self._merge(args, kwargs, opts)", "'options': deepcopy(opts)"],
                within="def clone(self, args=None, kwargs=None, **opts):",
            ),
        ],
        "required_claims": [
            claim("c1", "With extra args/kwargs/options it merges them via _merge (partial args prepended, kwargs and options merged); otherwise it reuses the existing ones.", ["e1"]),
            claim("c2", "Options are deep-copied so links/origins of the original are not modified; the new signature keeps task, immutable flag, subtask_type and _type.", ["e1"]),
        ],
    },
    {
        "id": "ho_cel_nl_task_routing",
        "repository": "celery",
        "category": "natural_language_discovery",
        "secondary_categories": ["configuration_runtime"],
        "difficulty": "medium",
        "query": "How does Celery decide which queue a task message goes to when "
        "routing rules with wildcard task names are configured?",
        "required_symbols": [
            sym("celery/app/routes.py", "MapRoute.__call__"),
            sym("celery/app/routes.py", "Router.route"),
            sym("celery/app/routes.py", "Router.expand_destination"),
        ],
        "evidence": [
            ev(
                "e1",
                "celery/app/routes.py",
                "elif '*' in k:",
                "return {'queue': route}",
                ["fnmatch.translate(k)", "for regex, route in self.patterns.items():"],
            ),
            ev(
                "e2",
                "celery/app/routes.py",
                "def route(self, options, name, args=(), kwargs=None, task_type=None):",
                "f'Queue {queue!r} missing from task_queues')",
                ["self.app.conf.task_default_queue", "raise QueueNotFound("],
            ),
        ],
        "required_claims": [
            claim("c1", "Route keys containing '*' are compiled with fnmatch into regex patterns; exact names are checked first, then patterns in order, and a plain string value means a queue name.", ["e1"]),
            claim("c2", "Router.route uses the first router that returns a route, merges it with options, and falls back to task_default_queue; queue names must exist in task_queues or QueueNotFound is raised.", ["e2"]),
        ],
    },
]


def compute(task: dict, root: Path) -> dict:
    out = dict(task)
    evidence = []
    for item in task["evidence"]:
        lines = (root / item["file"]).read_text(encoding="utf-8").splitlines()
        begin = 0
        if item.get("within"):
            begin = next(i for i, line in enumerate(lines) if item["within"] in line)
        start = next(
            i for i in range(begin, len(lines)) if item["start"].splitlines()[0] in lines[i]
        )
        end = next(
            i for i in range(start, len(lines)) if item["end"].splitlines()[0] in lines[i]
        )
        evidence.append(
            {
                "id": item["id"],
                "file": item["file"],
                "lines": [start + 1, end + 1],
                "anchors": item["anchors"],
            }
        )
    out["evidence"] = evidence
    out.setdefault("acceptable_alternatives", [])
    out.setdefault("hard_negatives", [])
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    roots = {name: Path(path).expanduser() for name, (path, _) in REPOS.items()}
    data = {
        "schema": "grounded-retrieval-tasks/1",
        "split": "final_holdout",
        "created": "2026-12-27",
        "provenance": (
            "Stage 31 final held-out set. Written from source reading only, "
            "before any Stage 31 retrieval change and without running any "
            "retrieval method on these questions. Same author as the toolkit: "
            "held out, but not blind or independent."
        ),
        "repositories": {
            name: {"local_path_hint": path, "revision": revision}
            for name, (path, revision) in REPOS.items()
        },
        "tasks": [compute(task, roots[task["repository"]]) for task in TASKS],
    }
    args.output.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {len(data['tasks'])} tasks to {args.output}")


if __name__ == "__main__":
    main()
