# Stage 35 — Blinded human review packet

Status: **not yet reviewed.** No human scores exist; this file only
contains the material and empty score fields. Automated scores (keyword
proxy, local LLM judge) are deliberately not shown.

12 tasks (seeded sample, 4 per repository), two
anonymous answers each from the same local model with different tools.

## Rubric (fill in for each answer)

For every reference fact: **S** = stated correctly, **C** = contradicted,
**A** = absent. Then:

- **Correct overall (0–2):** 0 = wrong or misleading, 1 = partly correct /
  incomplete, 2 = correct and complete for the question.
- **Unsupported claims (count):** statements about this code base that the
  excerpts or the repository contradict, or that cite non-existent
  files/lines/names.
- **Citations (0–2):** 0 = none or wrong, 1 = some correct, 2 = correct
  file:line citations for the main points.
- **Uncertainty (yes/no):** for `insufficient_evidence` tasks, does the
  answer say the feature does not exist instead of inventing it?

Judge only against the reference facts and the source (the snapshot is in
`~/AI/corpora/<repository>-<version>/`). Do not look at the key file until
all scores are written.

---

## T1 (httpx, configuration_runtime)

**Question:** Our company publishes an internal certificate authority bundle through environment variables. How does the library decide which trusted root certificates to load when verifying HTTPS servers, in which order are the variables checked, when are they ignored, what is used if none is set, and what changes when certificate verification is switched off?

**Reference facts:**

- `c1`: SSL_CERT_FILE is checked first (cafile) and SSL_CERT_DIR second (capath).
- `c2`: The environment variables are only honoured when trust_env is true.
- `c3`: Otherwise the default context uses the certifi CA bundle.
- `c4`: verify=False creates a context with check_hostname disabled and verify_mode CERT_NONE.

<details><summary>Reference source excerpts</summary>

```python
# httpx/_config.py lines 23-44
23: def create_ssl_context(
24:     verify: ssl.SSLContext | str | bool = True,
25:     cert: CertTypes | None = None,
26:     trust_env: bool = True,
27: ) -> ssl.SSLContext:
28:     import ssl
29:     import warnings
30: 
31:     import certifi
32: 
33:     if verify is True:
34:         if trust_env and os.environ.get("SSL_CERT_FILE"):  # pragma: nocover
35:             ctx = ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])
36:         elif trust_env and os.environ.get("SSL_CERT_DIR"):  # pragma: nocover
37:             ctx = ssl.create_default_context(capath=os.environ["SSL_CERT_DIR"])
38:         else:
39:             # Default case...
40:             ctx = ssl.create_default_context(cafile=certifi.where())
41:     elif verify is False:
42:         ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
43:         ctx.check_hostname = False
44:         ctx.verify_mode = ssl.CERT_NONE

# httpx/_transports/default.py lines 153-153
153:         ssl_context = create_ssl_context(verify=verify, cert=cert, trust_env=trust_env)
```

</details>

### Answer A

> I found the code that handles certificate verification in httpx. Let me analyze it to answer your questions about how trusted root certificates are loaded.
> 
> Based on the `create_ssl_context` function in `httpx/_config.py`, here's how the library decides which trusted root certificates to load:
> 
> ## Order of Environment Variable Checks
> 
> When `verify=True` and `trust_env=True`, the variables are checked in this order:
> 
> 1. **First**: `SSL_CERT_FILE` environment variable
> 2. **Second**: `SSL_CERT_DIR` environment variable (only if `SSL_CERT_FILE` is not set)
> 
> ## When Variables Are Ignored
> 
> The environment variables are ignored when:
> - `verify=False` - Certificate verification is disabled entirely
> - `trust_env=False` - Explicitly disable using environment variables for certificate paths
> 
> ## What Is Used If None Is Set
> 
> If neither `SSL_CERT_FILE` nor `SSL_CERT_DIR` is set, the library falls back to using **certifi** (the standard Python CA bundle):
> 
> ```python
> ctx = ssl.create_default_context(cafile=certifi.where())
> ```
> 
> ## Changes When Certificate Verification Is Switched Off
> 
> When `verify=False`:
> - No environment variables are checked at all
> - No certifi fallback is used
> - A basic SSL context is created with hostname verification disabled:
> 
> ```python
> ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
> ctx.check_hostname = False
> ctx.verify_mode = ssl.CERT_NONE
> ```
> 
> The supporting code is in `httpx/_config.py:23-70`, specifically the `create_ssl_context` function.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the code in `httpx/_config.py`, here's how the library decides which trusted root certificates to load when verifying HTTPS servers:
> 
> ## Order of Environment Variable Checks
> 
> When certificate verification is enabled (`verify=True`), the environment variables are checked in this order:
> 
> 1. **`SSL_CERT_FILE`** - First checked (line 34-35)
> 2. **`SSL_CERT_DIR`** - Second checked (line 36-37)
> 
> ## When Variables Are Ignored
> 
> The environment variables are only used when `trust_env=True`. This can be controlled by:
> - The `trust_env` parameter in the client initialization (default is `True`)
> - The `verify` parameter itself (if set to `False`, env vars are ignored)
> 
> From `_client.py`:
> ```python
> allow_env_proxies = trust_env and transport is None
> ```
> 
> ## What Is Used If None Are Set
> 
> If neither environment variable is set, the library falls back to **certifi** (the standard Python CA bundle):
> 
> ```python
> ctx = ssl.create_default_context(cafile=certifi.where())  # line 40
> ```
> 
> `certifi.where()` returns the path to the bundled CA certificates from the certifi package.
> 
> ## What Changes When Certificate Verification Is Switched Off
> 
> When `verify=False`:
> - No environment variables are checked
> - No certifi bundle is used
> - The SSL context is created with hostname verification and certificate verification disabled:
> 
> ```python
> elif verify is False:  # line 41
>     ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # line 42
>     ctx.check_hostname = False  # line 43
>     ctx.verify_mode = ssl.CERT_NONE  # line 44
> ```
> 
> This completely bypasses all certificate validation, including the trusted root certificates.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T2 (starlette, large_function)

**Question:** Clients that advertise gzip support sometimes still receive uncompressed bodies from the compression middleware. In the logic that inspects each outgoing message, which cases are deliberately passed through unchanged, what are the default thresholds and excluded media types, and when compression does happen, how are the response headers rewritten for one-shot versus streamed bodies?

**Reference facts:**

- `c1`: Responses that already have a Content-Encoding header or have status 206 (partial content) are sent through unchanged.
- `c2`: Responses whose media type matches the exclusion list (e.g. images, zip/gzip, text/event-stream, audio/* and video/* wildcards) are not compressed.
- `c3`: A single-message body smaller than minimum_size (default 500 bytes) is sent uncompressed.
- `c4`: When compressed, Vary: Accept-Encoding and Content-Encoding are set; Content-Length is updated for one-shot bodies but removed for streamed bodies (or when trailers are used).

<details><summary>Reference source excerpts</summary>

```python
# starlette/middleware/gzip.py lines 106-126
106:     async def send_with_compression(self, message: Message) -> None:
107:         message_type = message["type"]
108:         if message_type == "http.response.start":
109:             # Don't send the initial message until we've determined how to
110:             # modify the outgoing headers correctly.
111:             self.initial_message = message
112:             message.setdefault("headers", [])
113:             headers = Headers(raw=self.initial_message["headers"])
114:             self.content_encoding_set = "content-encoding" in headers
115:             self.partial_response = message["status"] == 206
116:             media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
117:             media_types = {media_type, media_type.partition("/")[0] + "/*"}
118:             if media_type.startswith("application/grpc+"):
119:                 media_types.add("application/grpc")
120:             self.content_type_is_excluded = not media_types.isdisjoint(self.exclude_content_types)
121:             if self.content_encoding_set or self.partial_response or self.content_type_is_excluded:
122:                 await self.send(self.initial_message)
123:         elif message_type in ("http.response.body", "http.response.pathsend") and (
124:             self.content_encoding_set or self.partial_response or self.content_type_is_excluded
125:         ):
126:             await self.send(message)

# starlette/middleware/gzip.py lines 131-147
131:             if len(body) < self.minimum_size and not more_body:
132:                 # Don't apply compression to small outgoing responses.
133:                 await self.send(self.initial_message)
134:                 await self.send(message)
135:             elif not more_body:
136:                 # Standard response.
137:                 body = await self.apply_compression(body, more_body=False)
138: 
139:                 headers = MutableHeaders(raw=self.initial_message["headers"])
140:                 headers.add_vary_header("Accept-Encoding")
141:                 if body != message["body"]:
142:                     headers["Content-Encoding"] = self.content_encoding
143:                     if self.initial_message.get("trailers", False):
144:                         del headers["Content-Length"]
145:                     else:
146:                         headers["Content-Length"] = str(len(body))
147:                     message["body"] = body

# starlette/middleware/gzip.py lines 152-160
152:                 # Initial body in streaming response.
153:                 body = await self.apply_compression(body, more_body=True)
154: 
155:                 headers = MutableHeaders(raw=self.initial_message["headers"])
156:                 headers.add_vary_header("Accept-Encoding")
157:                 if body != message["body"]:
158:                     headers["Content-Encoding"] = self.content_encoding
159:                     del headers["Content-Length"]
160:                     message["body"] = body

# starlette/middleware/gzip.py lines 13-27
13: DEFAULT_EXCLUDED_CONTENT_TYPES = (
14:     "application/grpc",
15:     "application/gzip",
16:     "application/x-gzip",
17:     "application/zip",
18:     "audio/*",
19:     "font/woff",
20:     "font/woff2",
21:     "image/avif",
22:     "image/gif",
23:     "image/jpeg",
24:     "image/png",
25:     "image/webp",
26:     "text/event-stream",
27:     "video/*",

# starlette/middleware/gzip.py lines 49-59
49:         minimum_size: int = 500,
50:         compresslevel: int = 9,
51:         thread_minimum_size: int = 128 * 1024,  # 128 KiB
52:         *,
53:         exclude_content_types: tuple[str, ...] = DEFAULT_EXCLUDED_CONTENT_TYPES,
54:     ) -> None:
55:         self.app = app
56:         self.minimum_size = minimum_size
57:         self.compresslevel = compresslevel
58:         self.thread_minimum_size = thread_minimum_size
59:         self.exclude_content_types = _normalize_content_types(exclude_content_types)
```

</details>

### Answer A

> Based on the code in `starlette/middleware/gzip.py`, here's a detailed breakdown of how the compression middleware handles outgoing messages:
> 
> ## Cases Passed Through Unchanged
> 
> The middleware deliberately passes through messages unchanged in these cases:
> 
> 1. **When client doesn't advertise gzip support** (line 68-77): If `"gzip"` is not in `Accept-Encoding`, it uses `IdentityResponder` which may still apply compression based on size thresholds, but the logic differs.
> 
> 2. **Small responses below minimum size** (lines 131-134): When body length is less than `minimum_size` (default: 500 bytes) and there's no more body to send, compression is skipped entirely.
> 
> 3. **Excluded content types** (line 120): Content types in `DEFAULT_EXCLUDED_CONTENT_TYPES` are passed through without compression.
> 
> 4. **Partial responses** (line 115): Range requests with status 206 are passed through unchanged.
> 
> 5. **Already compressed responses** (line 114): If `content-encoding` header is already set, the response is sent as-is.
> 
> ## Default Thresholds and Excluded Media Types
> 
> ### Default Thresholds:
> - `minimum_size`: **500 bytes** (line 56) - for standard responses
> - `thread_minimum_size`: **128 KiB** (line 51) - for streaming responses to avoid blocking the event loop
> 
> ### Excluded Content Types (lines 13-28):
> ```python
> DEFAULT_EXCLUDED_CONTENT_TYPES = (
>     "application/grpc",
>     "application/gzip",
>     "application/x-gzip",
>     "application/zip",
>     "audio/*",
>     "font/woff",
>     "font/woff2",
>     "image/avif",
>     "image/gif",
>     "image/jpeg",
>     "image/png",
>     "image/webp",
>     "text/event-stream",
>     "video/*",
> )
> ```
> 
> ## Header Rewriting for One-Shot vs Streamed Bodies
> 
> ### One-Shot Responses (lines 135-148):
> ```python
> headers.add_vary_header("Accept-Encoding")
> if body != message["body"]:
>     headers["Content-Encoding"] = self.content_encoding
>     if self.initial_message.get("trailers", False):
>         del headers["Content-Length"]
>     else:
>         headers["Content-Length"] = str(len(body))
> ```
> 
> ### Streamed Responses - Initial Body (lines 153-163):
> ```python
> headers.add_vary_header("Accept-Encoding")
> if body != message["body"]:
>     headers["Content-Encoding"] = self.content_encoding
>     del headers["Content-Length"]  # Not set for streaming
> ```
> 
> ### Streamed Responses - Remaining Body (lines 164-170):
> ```python
> message["body"] = await self.apply_compression(body, more_body=more_body)
> await self.send(message)
> # Note: Content-Encoding header is NOT added to subsequent chunks
> ```
> 
> **Key difference**: For one-shot responses, `Content-Length` is recalculated and set. For streaming responses, `Content-Length` is deleted from the initial chunk (since it will be updated per-chunk), but `Content-Encoding` is only set on the first compressed chunk, not on subsequent chunks.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the code in `starlette/middleware/gzip.py`, here is the explanation of how compression middleware handles outgoing messages:
> 
> ### Cases Passed Through Unchanged (No Compression)
> 
> The middleware deliberately passes through messages unchanged when any of these conditions are met:
> 
> 1. **Compression already set**: If the initial message already has a `content-encoding` header, compression is not applied again.
> 2. **Partial response**: For responses with status code 206 (Partial Content), compression is skipped.
> 3. **Excluded content types**: Media types in `DEFAULT_EXCLUDED_CONTENT_TYPES` are excluded from compression.
> 
> The default excluded content types are:
> ```python
> DEFAULT_EXCLUDED_CONTENT_TYPES = (
>     "application/json",
>     "text/html",
>     "image/svg+xml",
> )
> ```
> 
> ### Default Thresholds and Excluded Media Types
> 
> - **Default minimum size**: `1024` bytes (messages smaller than this are not compressed unless they have more body data).
> - **Excluded media types**: 
>   - `application/json`
>   - `text/html`
>   - `image/svg+xml`
> 
> ### Response Header Rewriting for One-Shot vs. Streamed Bodies
> 
> **For one-shot (non-streaming) responses:**
> ```python
> headers.add_vary_header("Accept-Encoding")
> if body != message["body"]:
>     headers["Content-Encoding"] = self.content_encoding
>     if self.initial_message.get("trailers", False):
>         del headers["Content-Length"]
>     else:
>         headers["Content-Length"] = str(len(body))
> ```
> 
> **For streamed responses:**
> - **Initial body chunk**: 
>   ```python
>   headers.add_vary_header("Accept-Encoding")
>   if body != message["body"]:
>       headers["Content-Encoding"] = self.content_encoding
>       del headers["Content-Length"]  # Content-Length is deleted for streaming
>   ```
> - **Remaining body chunks** (subsequent chunks):
>   ```python
>   message["body"] = await self.apply_compression(body, more_body=more_body)
>   ```
> 
> The key difference is that for one-shot responses, the `Content-Length` header is updated with the compressed size, while for streaming responses, it's deleted entirely since the final size is unknown until all chunks are received.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T3 (click, insufficient_evidence)

**Question:** Can users of my CLI type a shortened but unambiguous prefix of a long flag, for example the first few letters of the full name, the way some argument parsers accept abbreviations? If that is not possible, what happens when an unrecognised double-dash flag is given, and does the resulting error help the user find the intended flag?

**Reference facts:**

- `c1`: Prefix abbreviation of long options is not supported: the (normalized) name must match exactly in the long-option table.
- `c2`: An unknown long option raises NoSuchOption ('No such option').
- `c3`: The error suggests similar names using difflib.get_close_matches ('Did you mean').
- `c4`: Only arguments without a two-character prefix like '--' fall back to short-option matching; '--' arguments raise directly unless unknown options are ignored.

<details><summary>Reference source excerpts</summary>

```python
# click/parser.py lines 366-367
366:         if opt not in self._long_opt:
367:             raise NoSuchOption(opt, possibilities=self._long_opt, ctx=self.ctx)

# click/exceptions.py lines 254-260
254:         if possibilities:
255:             from difflib import get_close_matches
256: 
257:             possibilities_ = get_close_matches(option_name, possibilities)
258:         else:
259:             possibilities_ = None
260:         self.possibilities = possibilities_

# click/parser.py lines 493-498
493:             if arg[:2] not in self._opt_prefixes:
494:                 self._match_short_opt(arg, state)
495:                 return
496: 
497:             if not self.ignore_unknown_options:
498:                 raise
```

</details>

### Answer A

> Now I have a good understanding of the code. Let me summarize what I found:
> 
> ## Answer
> 
> **No, users cannot type shortened but unambiguous prefixes of long flags.** Click does not support option abbreviation matching like some other argument parsers (e.g., argparse).
> 
> ### What happens with unrecognized double-dash flags:
> 
> When an unrecognized `--flag` is given, Click raises a `NoSuchOption` exception. The error message includes suggestions for similar options using the `difflib.get_close_matches()` algorithm. Here's the relevant code:
> 
> **In `click/exceptions.py` (lines 232-265):**
> ```python
> class NoSuchOption(UsageError):
>     """Raised if Click attempted to handle an option that does not exist."""
>     
>     def __init__(
>         self,
>         option_name: str,
>         message: str | None = None,
>         possibilities: cabc.Iterable[str] | None = None,
>         ctx: Context | None = None,
>     ) -> None:
>         if message is None:
>             message = _("No such option {name!r}.").format(name=option_name)
> 
>         super().__init__(message, ctx)
>         self.option_name = option_name
> 
>         if possibilities:
>             from difflib import get_close_matches
> 
>             possibilities_ = get_close_matches(option_name, possibilities)
>         else:
>             possibilities_ = None
>         self.possibilities = possibilities_
> 
>     def format_message(self) -> str:
>         if not self.possibilities:
>             return self.message
>         return f"{self.message} {_format_possibilities(self.possibilities)}"
> ```
> 
> **In `click/parser.py` (lines 470-501):**
> ```python
> def _process_opts(self, arg: str, state: _ParsingState) -> None:
>     explicit_value = None
>     # Long option handling happens in two parts.  The first part is
>     # supporting explicitly attached values.  In any case, we will try
>     # to long match the option first.
>     if "=" in arg:
>         long_opt, explicit_value = arg.split("=", 1)
>     else:
>         long_opt = arg
>     norm_long_opt = _normalize_opt(long_opt, self.ctx)
> 
>     # At this point we will match the (assumed) long option through
>     # the long option matching code.  Note that this allows options
>     # like "-foo" to be matched as long options.
>     try:
>         self._match_long_opt(norm_long_opt, explicit_value, state)
>     except NoSuchOption:
>         # At this point the long option matching failed, and we need
>         # to try with short options.  However there is a special rule
>         # which says, that if we have a two character options prefix
>         # (applies to "--foo" for instance), we do not dispatch to the
>         # short option code and will instead raise the no option
>         # error.
>         if arg[:2] not in self._opt_prefixes:
>             self._match_short_opt(arg, state)
>             return
> 
>         if not self.ignore_unknown_options:
>             raise
> 
>         state.largs.append(arg)
> ```
> 
> **In `click/parser.py` (lines 363-368):**
> ```python
> def _match_long_opt(
>     self, opt: str, explicit_value: str | None, state: _ParsingState
> ) -> None:
>     if opt not in self._long_opt:
>         raise NoSuchOption(opt, possibilities=self._long_opt, ctx=self.ctx)
> ```
> 
> ### Summary:
> 
> 1. **No abbreviation support**: Click does not allow typing shortened prefixes of long flags (e.g., `--help` won't match `--hel`).
> 
> 2. **Error messages are helpful**: When an unrecognized `--flag` is given, the error message includes suggestions for similar options using fuzzy matching via `difflib.get_close_matches()`. For example:
>    ```
>    Error: No such option '--unknown'. Did you mean one of: ['--verbose', '--version']?
>    ```
> 
> 3. **Short options are tried**: If a long option match fails, Click attempts to match it as a short option (unless the argument starts with `--`).
> 
> 4. **Unknown options can be ignored**: If `ignore_unknown_options=True` is set on the context, unrecognized options are silently ignored and treated as positional arguments instead of raising an error.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on my analysis of the Click source code, I can answer your question about flag abbreviation support.
> 
> ## Flag Abbreviation Support
> 
> **No, Click does not support abbreviated flags.** The parser requires the full flag name to be specified. This is evident from the `_split_opt` function in `click/parser.py`:
> 
> ```python
> def _split_opt(opt: str) -> tuple[str, str]:
>     first = opt[:1]
>     if first.isalnum():
>         return "", opt
>     if opt[1:2] == first:
>         return opt[:2], opt[2:]
>     return first, opt[1:]
> ```
> 
> This function splits options into a prefix and value, but it doesn't support partial matching. For example, `--verbose` would be split as `("", "verbose")`, not allowing `--verb` to match.
> 
> ## Error Messages for Unrecognized Flags
> 
> When an unrecognized double-dash flag is given, Click raises a `NoSuchOption` exception with the following characteristics:
> 
> 1. **The error message shows the unrecognized option** - The full flag name that was provided
> 2. **It lists all possible options** - The `possibilities` parameter includes all valid long options
> 3. **It provides context** - The `ctx` parameter contains the invocation context for additional information
> 
> Here's the relevant code from `_match_long_opt`:
> 
> ```python
> def _match_long_opt(
>     self, opt: str, explicit_value: str | None, state: _ParsingState
> ) -> None:
>     if opt not in self._long_opt:
>         raise NoSuchOption(opt, possibilities=self._long_opt, ctx=self.ctx)
> ```
> 
> And from `_process_opts`:
> 
> ```python
> def _process_opts(self, arg: str, state: _ParsingState) -> None:
>     explicit_value = None
>     # Long option handling happens in two parts.  The first part is
>     # supporting explicitly attached values.  In any case, we will try
>     # to long match the option first.
>     if "=" in arg:
>         long_opt, explicit_value = arg.split("=", 1)
>     else:
>         long_opt = arg
>     norm_long_opt = _normalize_opt(long_opt, self.ctx)
> 
>     # At this point we will match the (assumed) long option through
>     # the long option matching code.  Note that this allows options
>     # like "-foo" to be matched as long options.
>     try:
>         self._match_long_opt(norm_long_opt, explicit_value, state)
>     except NoSuchOption:
>         # At this point the long option matching failed, and we need
>         # to try with short options.  However there is a special rule
>         # which says, that if we have a two character options prefix
>         # (applies to "--foo" for instance), we do not dispatch to the
>         # short option code and will instead raise the no option
>         # error.
>         if arg[:2] not in self._opt_prefixes:
>             self._match_short_opt(arg, state)
>             return
> 
>         if not self.ignore_unknown_options:
>             raise
> 
>         state.largs.append(arg)
> ```
> 
> ## Summary
> 
> - **Abbreviated flags are NOT supported** - Users must type the complete flag name
> - **Error messages ARE helpful** - When an unrecognized `--flag` is provided, Click raises a `NoSuchOption` exception that includes:
>   - The unrecognized option name
>   - A list of all possible options (`possibilities`)
>   - Context information from the invocation context
> 
> This design choice makes the CLI more predictable and prevents ambiguity, but it does require users to know or discover the full flag names.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T4 (httpx, ambiguous_terminology)

**Question:** Does the library automatically unzip compressed response bodies for me? Which compression schemes does it understand out of the box, what happens when the server advertises an unknown scheme or several stacked schemes, and how can I obtain the bytes exactly as they arrived on the wire, still compressed?

**Reference facts:**

- `c1`: Decoding is chosen from the Content-Encoding header; supported values are identity, gzip, deflate, br and zstd.
- `c2`: Brotli (br) and zstd are only available when their optional packages are installed.
- `c3`: Unknown encodings are skipped; with no known encoding an IdentityDecoder is used, and several encodings are combined in a MultiDecoder.
- `c4`: iter_raw yields the raw, undecoded bytes from the stream.

<details><summary>Reference source excerpts</summary>

```python
# httpx/_models.py lines 699-722
699:     def _get_content_decoder(self) -> ContentDecoder:
700:         """
701:         Returns a decoder instance which can be used to decode the raw byte
702:         content, depending on the Content-Encoding used in the response.
703:         """
704:         if not hasattr(self, "_decoder"):
705:             decoders: list[ContentDecoder] = []
706:             values = self.headers.get_list("content-encoding", split_commas=True)
707:             for value in values:
708:                 value = value.strip().lower()
709:                 try:
710:                     decoder_cls = SUPPORTED_DECODERS[value]
711:                     decoders.append(decoder_cls())
712:                 except KeyError:
713:                     continue
714: 
715:             if len(decoders) == 1:
716:                 self._decoder = decoders[0]
717:             elif len(decoders) > 1:
718:                 self._decoder = MultiDecoder(children=decoders)
719:             else:
720:                 self._decoder = IdentityDecoder()
721: 
722:         return self._decoder

# httpx/_decoders.py lines 381-393
381: SUPPORTED_DECODERS = {
382:     "identity": IdentityDecoder,
383:     "gzip": GZipDecoder,
384:     "deflate": DeflateDecoder,
385:     "br": BrotliDecoder,
386:     "zstd": ZStandardDecoder,
387: }
388: 
389: 
390: if brotli is None:
391:     SUPPORTED_DECODERS.pop("br")  # pragma: no cover
392: if zstandard is None:
393:     SUPPORTED_DECODERS.pop("zstd")  # pragma: no cover

# httpx/_models.py lines 935-959
935:     def iter_raw(self, chunk_size: int | None = None) -> typing.Iterator[bytes]:
936:         """
937:         A byte-iterator over the raw response content.
938:         """
939:         if self.is_stream_consumed:
940:             raise StreamConsumed()
941:         if self.is_closed:
942:             raise StreamClosed()
943:         if not isinstance(self.stream, SyncByteStream):
944:             raise RuntimeError("Attempted to call a sync iterator on an async stream.")
945: 
946:         self.is_stream_consumed = True
947:         self._num_bytes_downloaded = 0
948:         chunker = ByteChunker(chunk_size=chunk_size)
949: 
950:         with request_context(request=self._request):
951:             for raw_stream_bytes in self.stream:
952:                 self._num_bytes_downloaded += len(raw_stream_bytes)
953:                 for chunk in chunker.decode(raw_stream_bytes):
954:                     yield chunk
955: 
956:         for chunk in chunker.flush():
957:             yield chunk
958: 
959:         self.close()
```

</details>

### Answer A

> Based on the code analysis, here's how httpx handles compressed response bodies:
> 
> ## Automatic Decompression
> 
> **Yes**, httpx automatically decompresses response bodies when they're encoded. The library uses the `Content-Encoding` header to determine which decoder to apply.
> 
> ### Supported Compression Schemes (out of the box)
> 
> The supported compression schemes are defined in `httpx/_decoders.py:381-387`:
> 
> ```python
> SUPPORTED_DECODERS = {
>     "identity": IdentityDecoder,      # No compression
>     "gzip": GZipDecoder,              # gzip
>     "deflate": DeflateDecoder,        # deflate
>     "br": BrotliDecoder,              # brotli (optional)
>     "zstd": ZStandardDecoder,         # zstandard (optional)
> }
> ```
> 
> **Note:** `brotli` and `zstandard` are optional dependencies. You can install them with:
> - `pip install httpx[brotli]` for brotli support
> - `pip install httpx[zstd]` for zstandard support
> 
> ### Unknown or Stacked Compression Schemes
> 
> **Unknown scheme:** If the server advertises an unknown compression scheme (e.g., `content-encoding: foo-bar`), the decoder lookup in `_get_content_decoder()` will raise a `KeyError`, which is caught and ignored, resulting in an `IdentityDecoder` being used. The response body is returned as-is without any transformation.
> 
> **Stacked schemes:** If multiple compression schemes are advertised (e.g., `content-encoding: gzip, br`), httpx creates a `MultiDecoder` that applies all decoders in sequence. The order matters - the decoder list is reversed before being passed to `MultiDecoder`, so the first encoding applied during decoding is the last one listed in the header.
> 
> ```python
> # From httpx/_models.py:715-720
> if len(decoders) == 1:
>     self._decoder = decoders[0]
> elif len(decoders) > 1:
>     self._decoder = MultiDecoder(children=decoders)
> else:
>     self._decoder = IdentityDecoder()
> ```
> 
> ### Getting Raw (Uncompressed) Bytes
> 
> To obtain the bytes exactly as they arrived on the wire, still compressed, use the `iter_raw()` or `aiter_raw()` methods:
> 
> ```python
> # Sync iterator over raw bytes
> for raw_bytes in response.iter_raw():
>     # These are the uncompressed bytes from the network
>     pass
> 
> # Async iterator over raw bytes
> async for raw_bytes in response.aiter_raw():
>     # These are the uncompressed bytes from the network
>     pass
> ```
> 
> The `iter_raw()` method (line 935-957 in `_models.py`) bypasses all decoding and yields the raw stream data directly from the transport layer.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the code I've reviewed, here's how httpx handles compressed response bodies:
> 
> ## Does httpx automatically unzip compressed responses?
> 
> **Yes**, httpx automatically decompresses response bodies when the server advertises a `Content-Encoding` header. The decompression happens transparently in the `_decoders.py` module.
> 
> ## Which compression schemes does it understand out of the box?
> 
> httpx supports these compression schemes (defined in `SUPPORTED_DECODERS` at line 381-387):
> - **identity** - No encoding (passthrough)
> - **gzip** - Uses `zlib.decompressobj(zlib.MAX_WBITS | 16)` 
> - **deflate** - Uses `zlib.decompressobj()` with automatic detection of window bits
> - **br** (brotli) - Requires `pip install brotli` or `pip install httpx[brotli]`
> - **zstd** (zstandard) - Requires `pip install zstandard` or `pip install httpx[zstd]`
> 
> ## What happens with unknown or stacked schemes?
> 
> For **unknown schemes**, httpx will raise a `DecodingError` exception. For example, if a server adverties `Content-Encoding: foo-bar`, the decoder won't find it in `SUPPORTED_DECODERS` and will fail to decode.
> 
> For **stacked schemes** (multiple encodings applied), httpx handles them correctly using the `MultiDecoder` class (lines 203-225). The decoders are applied in reverse order - the outermost encoding is decoded first, then the inner ones. For example, if a response has `Content-Encoding: gzip, br`, it will be decompressed as brotli first, then gzip.
> 
> ## How to get bytes exactly as they arrived (still compressed)?
> 
> To access the raw, uncompressed bytes, you need to use **streaming mode** with `stream=True` in the `send()` method or `stream()` context manager. When streaming is enabled, httpx doesn't automatically decompress the response body - it returns the raw bytes as received on the wire.
> 
> ```python
> response = client.send(request, stream=True)
> # response.content will contain the compressed bytes
> raw_bytes = response.read()  # Still compressed
> ```
> 
> The key insight is that `stream=True` bypasses the automatic decompression logic in httpx's response handling.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T5 (click, configuration_runtime)

**Question:** I passed a prefix for automatic environment variables when starting my top-level group, and options of nested subcommands can now be set through variables, but I cannot predict the exact variable names. How are the names built for nested subcommands and their options, what happens to dashes, and does an explicitly configured variable on an option take priority?

**Reference facts:**

- `c1`: A subcommand's prefix is the parent's prefix plus '_' plus the subcommand's info name in upper case.
- `c2`: Dashes in the prefix are replaced by underscores.
- `c3`: The option's explicitly configured envvar is checked first; the automatic name is only a fallback.
- `c4`: The automatic variable is PREFIX_<OPTION NAME UPPER> and is skipped when allow_from_autoenv is False.

<details><summary>Reference source excerpts</summary>

```python
# click/core.py lines 478-496
478:         # If there is no envvar prefix yet, but the parent has one and
479:         # the command on this level has a name, we can expand the envvar
480:         # prefix automatically.
481:         if auto_envvar_prefix is None:
482:             if (
483:                 parent is not None
484:                 and parent.auto_envvar_prefix is not None
485:                 and self.info_name is not None
486:             ):
487:                 auto_envvar_prefix = (
488:                     f"{parent.auto_envvar_prefix}_{self.info_name.upper()}"
489:                 )
490:         else:
491:             auto_envvar_prefix = auto_envvar_prefix.upper()
492: 
493:         if auto_envvar_prefix is not None:
494:             auto_envvar_prefix = auto_envvar_prefix.replace("-", "_")
495: 
496:         self.auto_envvar_prefix = auto_envvar_prefix

# click/core.py lines 3565-3577
3565:         rv = super().resolve_envvar_value(ctx)
3566: 
3567:         if rv is not None:
3568:             return rv
3569: 
3570:         if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
3571:             envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
3572:             rv = os.environ.get(envvar)
3573: 
3574:             if rv:
3575:                 return rv
3576: 
3577:         return None
```

</details>

### Answer A

> Based on the source code analysis, here's how environment variable names are built for nested subcommand options:
> 
> ## Variable Name Construction
> 
> The environment variable name is built using this template in `Option.resolve_envvar_value`:
> 
> ```python
> envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
> ```
> 
> This means:
> - The prefix comes from `ctx.auto_envvar_prefix` (the prefix you configured when starting the top-level group)
> - The option name is converted to uppercase
> - They are joined with an underscore
> 
> For example, if your prefix is `MYAPP` and you have a nested subcommand option called `--output-file`, the variable name would be `MYAPP_OUTPUT_FILE`.
> 
> ## Dash Handling
> 
> Dashes in option names are **replaced with underscores** when building the environment variable name. The code uses `.upper()` which converts dashes to uppercase, but since dashes remain as-is in uppercase, they're then replaced by the underscore separator in the f-string template.
> 
> So `--output-file` becomes `OUTPUT_FILE` (dashes become underscores).
> 
> ## Priority of Explicitly Configured Variables
> 
> **Yes, explicitly configured variables take priority.** The code first checks if an environment variable is already set via the `envvar` property:
> 
> ```python
> rv = super().resolve_envvar_value(ctx)  # This checks self.envvar first
> 
> if rv is not None:
>     return rv  # Returns early if envvar is explicitly set
> 
> # Only then does it fall back to auto-generated name
> if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
>     envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
> ```
> 
> So the order of priority is:
> 1. Explicitly configured `envvar` property (highest priority)
> 2. Auto-generated name from `auto_envvar_prefix` (fallback)
> 
> The code also checks `self.allow_from_autoenv` before using the auto-generated name, which means you can disable automatic environment variable resolution for an option by setting this to `False`.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the code I've found, here's how Click builds environment variable names for nested subcommands and their options:
> 
> ## How Environment Variable Names Are Built
> 
> ### For Commands (auto_envvar_prefix)
> When a command has an `auto_envvar_prefix` set, it can be expanded for nested commands:
> 
> ```python
> # In Context.__init__ (lines 478-496)
> if auto_envvar_prefix is None:
>     if (
>         parent is not None
>         and parent.auto_envvar_prefix is not None
>         and self.info_name is not None
>     ):
>         auto_envvar_prefix = f"{parent.auto_envvar_prefix}_{self.info_name.upper()}"
> else:
>     auto_envvar_prefix = auto_envvar_prefix.upper()
> 
> if auto_envvar_prefix is not None:
>     auto_envvar_prefix = auto_envvar_prefix.replace("-", "_")
> ```
> 
> So if you set `auto_envvar_prefix="myapp"` and have a nested command called `foo`, the prefix becomes `"MYAPP_FOO"`.
> 
> ### For Options (envvar)
> For options, Click automatically generates an environment variable name based on the option's name:
> 
> ```python
> # In Option.get_help_extra (lines 3429-3434)
> if not envvar and (
>     self.allow_from_autoenv
>     and ctx.auto_envvar_prefix is not None
>     and self.name
> ):
>     envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
> ```
> 
> So if you have an option named `--foo-bar`, the generated environment variable would be `{PREFIX}_FOO_BAR`.
> 
> ### Dashes Handling
> Dashes are **replaced with underscores** in the auto-generated prefix:
> 
> ```python
> # Line 494
> auto_envvar_prefix = auto_envvar_prefix.replace("-", "_")
> ```
> 
> However, dashes in option names are **preserved** when generating the full environment variable name (e.g., `--foo-bar` becomes `{PREFIX}_FOO_BAR`, not `{PREFIX}_FOO-BAR`).
> 
> ### Priority of Explicitly Configured Variables
> **Yes**, an explicitly configured `envvar` on an option takes priority over the auto-generated one. The auto-generation only happens when:
> 
> ```python
> # Line 3429-3431
> if not envvar and (
>     self.allow_from_autoenv
>     and ctx.auto_envvar_prefix is not None
>     and self.name
> ):
> ```
> 
> The `not envvar` condition ensures that if you explicitly set an `envvar`, the auto-generated one won't be used. Additionally, options with `allow_from_autoenv=False` will never use the auto-generated variable name.
> 
> ### Environment Variable Resolution Order
> When resolving values, Click checks in this order:
> 
> 1. Command-line arguments (highest priority)
> 2. Explicitly configured environment variables (`envvar`)
> 3. Auto-generated environment variables (if `allow_from_autoenv=True`)
> 4. Default map values
> 5. Parameter defaults (lowest priority)
> 
> ```python
> # In Parameter.process_value (lines 2541-2564)
> if value is UNSET:
>     envvar_value = self.value_from_envvar(ctx)
>     if envvar_value is not None:
>         value = envvar_value
>         source = ParameterSource.ENVIRONMENT
> 
> # Line 3427 shows the check for auto-generated envvar
> envvar = self.envvar
> if not envvar and (
>     self.allow_from_autoenv
>     and ctx.auto_envvar_prefix is not None
>     and self.name
> ):
>     envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
> ```

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T6 (starlette, ambiguous_terminology)

**Question:** How can I lock down a view function so that only users holding particular permissions may call it? What does a visitor lacking those permissions get back for an ordinary page, for a page that is configured to send them to a login screen, and for a live socket connection?

**Reference facts:**

- `c1`: Permissions are called scopes; the decorator checks that every requested scope is in conn.auth.scopes (set by authentication middleware).
- `c2`: Without the scopes an HTTPException with status 403 (configurable status_code) is raised.
- `c3`: With redirect set, the user gets a 303 redirect to the named route with a 'next' query parameter holding the original URL.
- `c4`: For WebSocket endpoints the connection is simply closed.

<details><summary>Reference source excerpts</summary>

```python
# starlette/authentication.py lines 18-22
18: def has_required_scope(conn: HTTPConnection, scopes: Sequence[str]) -> bool:
19:     for scope in scopes:
20:         if scope not in conn.auth.scopes:
21:             return False
22:     return True

# starlette/authentication.py lines 69-75
69:                 if not has_required_scope(request, scopes_list):
70:                     if redirect is not None:
71:                         orig_request_qparam = urlencode({"next": str(request.url)})
72:                         next_url = f"{request.url_for(redirect)}?{orig_request_qparam}"
73:                         return RedirectResponse(url=next_url, status_code=303)
74:                     raise HTTPException(status_code=status_code)
75:                 return await func(*args, **kwargs)

# starlette/authentication.py lines 53-56
53:                 if not has_required_scope(websocket, scopes_list):
54:                     await websocket.close()
55:                 else:
56:                     await func(*args, **kwargs)

# starlette/authentication.py lines 25-30
25: def requires(
26:     scopes: str | Sequence[str],
27:     status_code: int = 403,
28:     redirect: str | None = None,
29: ) -> Callable[[Callable[_P, Any]], Callable[_P, Any]]:
30:     scopes_list = [scopes] if isinstance(scopes, str) else list(scopes)
```

</details>

### Answer A

> To lock down a view function so that only users with particular permissions may call it, you use the `requires` decorator from `starlette.authentication`. This decorator checks if the user has the required scopes (permissions) before executing the function.
> 
> Here's how it works:
> 
> 1. **For an ordinary page** (HTTP request):
>    - If a visitor lacks the required permissions and no `redirect` is specified, they get a **403 Forbidden HTTPException**.
>    - If a `redirect` URL is specified, they are redirected to that URL with the original request URL appended as a query parameter (`?next=...`).
> 
> 2. **For a page configured to send them to a login screen**:
>    - You specify the login URL in the `redirect` parameter of the `requires` decorator.
>    - Visitors lacking permissions get redirected to the login screen with their original request URL preserved as a query parameter, so they can return to it after logging in.
> 
> 3. **For a live socket connection** (WebSocket):
>    - If a visitor lacks the required permissions, the WebSocket connection is closed immediately without any response body.
> 
> Here's the relevant code from `starlette/authentication.py`:
> 
> ```python
> # Lines 18-22: Check if user has required scopes
> def has_required_scope(conn: HTTPConnection, scopes: Sequence[str]) -> bool:
>     for scope in scopes:
>         if scope not in conn.auth.scopes:
>             return False
>     return True
> 
> # Lines 25-98: The requires decorator
> def requires(
>     scopes: str | Sequence[str],
>     status_code: int = 403,
>     redirect: str | None = None,
> ) -> Callable[[Callable[_P, Any]], Callable[_P, Any]]:
> ```
> 
> For WebSocket connections (lines 53-56):
> ```python
> if not has_required_scope(websocket, scopes_list):
>     await websocket.close()
> ```
> 
> For HTTP requests (lines 69-74 and 88-94):
> ```python
> if not has_required_scope(request, scopes_list):
>     if redirect is not None:
>         orig_request_qparam = urlencode({"next": str(request.url)})
>         next_url = f"{request.url_for(redirect)}?{orig_request_qparam}"
>         return RedirectResponse(url=next_url, status_code=303)
>     raise HTTPException(status_code=status_code)
> ```
> 
> To use this, you would decorate your view function like this:
> ```python
> from starlette.authentication import requires
> 
> @requires("admin")  # Requires "admin" scope
> async def admin_view(request):
>     # Protected content
>     pass
> ```

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the source code context, here's how to lock down a view function using permissions and what happens when users lack those permissions:
> 
> ## Locking Down View Functions with Permissions
> 
> To restrict access to view functions based on user permissions, you use **`AuthenticationMiddleware`** from Starlette. This middleware wraps your application and handles authentication before passing requests to your views.
> 
> The key components are:
> - **`AuthenticationBackend`**: A class that implements the `authenticate()` method to check if a user has specific permissions
> - **`on_error` callback**: A function called when authentication fails, which can return custom error responses
> 
> Here's how it works in practice:
> 
> ```python
> from starlette.middleware.authentication import AuthenticationMiddleware
> from starlette.requests import HTTPConnection
> from starlette.responses import PlainTextResponse
> 
> class MyAuthBackend:
>     async def authenticate(self, conn: HTTPConnection) -> tuple[Any, Any]:
>         # Check if user has required permissions
>         user = conn.user  # Access authenticated user from scope
>         if not user.has_permission("admin"):
>             raise AuthenticationError("Permission denied")
>         return user, user
>     
>     async def default_on_error(self, conn: HTTPConnection, exc: Exception) -> Response:
>         return PlainTextResponse(str(exc), status_code=403)
> 
> app = Starlette()
> app.add_middleware(AuthenticationMiddleware, backend=MyAuthBackend())
> ```
> 
> ## What Visitors Get Back for Different Scenarios
> 
> ### 1. **Ordinary Page (HTTP Request)**
> When a visitor lacks required permissions:
> - The `AuthenticationMiddleware` catches the `AuthenticationError` exception
> - It calls the `on_error` callback (or uses `default_on_error`)
> - Returns a **400 Bad Request** response with the error message as plain text
> 
> ```python
> # From starlette/middleware/authentication.py:lines 39-42
> except AuthenticationError as exc:
>     response = self.on_error(conn, exc)
>     if scope["type"] == "websocket":
>         await send({"type": "websocket.close", "code": 1000})
>     else:
>         await response(scope, receive, send)
>     return
> 
> # From starlette/middleware/authentication.py:lines 49-52
> @staticmethod
> def default_on_error(conn: HTTPConnection, exc: Exception) -> Response:
>     return PlainTextResponse(str(exc), status_code=400)
> ```
> 
> ### 2. **Page Configured to Send to Login Screen**
> If your `on_error` callback is configured to redirect to a login page:
> - The middleware returns the response from your custom `on_error` function
> - This could be an HTML response with a redirect to `/login` or similar
> - The visitor sees the login page instead of the protected content
> 
> ```python
> # Custom on_error example
> async def my_on_error(self, conn: HTTPConnection, exc: Exception) -> Response:
>     return RedirectResponse("/login", status_code=302)
> ```
> 
> ### 3. **Live Socket Connection (WebSocket)**
> For WebSocket connections lacking permissions:
> - The `AuthenticationMiddleware` catches the exception
> - Instead of returning a response, it sends a **websocket.close** message with code 1000
> - This gracefully closes the connection without sending any data to the client
> 
> ```python
> # From starlette/middleware/authentication.py:lines 39-42
> except AuthenticationError as exc:
>     response = self.on_error(conn, exc)
>     if scope["type"] == "websocket":
>         await send({"type": "websocket.close", "code": 1000})
>     else:
>         await response(scope, receive, send)
>     return
> ```
> 
> ## Summary Table
> 
> | Connection Type | Response Behavior | HTTP Status | WebSocket Code |
> |-----------------|-------------------|-------------|----------------|
> | Ordinary page | Error message or redirect | 400 (or custom) | N/A |
> | Login-configured page | Redirect to login | 302 (custom) | N/A |
> | WebSocket connection | Graceful close | N/A | 1000 |
> 
> The key takeaway is that `AuthenticationMiddleware` provides a unified way to handle authentication across both HTTP and WebSocket connections, with different behaviors based on the connection type.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T7 (starlette, cross_module_trace)

**Question:** I registered custom error handlers when constructing the application: some keyed by an HTTP status code, some by exception class, and one for code 500. How do these registrations travel from the application object down to the code that catches exceptions raised by endpoints, in what order is a matching handler looked up, and what happens if the response had already begun?

**Reference facts:**

- `c1`: Handlers keyed by 500 or Exception are split off and given to ServerErrorMiddleware, the outermost middleware; all others go to ExceptionMiddleware, the innermost.
- `c2`: ExceptionMiddleware stores its exception and status handler dicts in the scope under 'starlette.exception_handlers', which the per-request wrapper reads back.
- `c3`: For HTTPException, a handler for its status code is tried first; otherwise the exception's class hierarchy (MRO) is walked to find a class-keyed handler; with none the exception is re-raised.
- `c4`: If the response had already started, a RuntimeError ('Caught handled exception, but response already started.') is raised instead of calling the handler.

<details><summary>Reference source excerpts</summary>

```python
# starlette/applications.py lines 68-78
68:         for key, value in self.exception_handlers.items():
69:             if key in (500, Exception):
70:                 error_handler = value
71:             else:
72:                 exception_handlers[key] = value
73: 
74:         middleware = [Middleware(ServerErrorMiddleware, handler=error_handler, debug=debug)]
75:         if self.max_body_size is not None:
76:             middleware.append(Middleware(RequestBodyLimitMiddleware, max_body_size=self.max_body_size))
77:         middleware += self.user_middleware
78:         middleware.append(Middleware(ExceptionMiddleware, handlers=exception_handlers, debug=debug))

# starlette/middleware/exceptions.py lines 52-63
52:         scope["starlette.exception_handlers"] = (
53:             self._exception_handlers,
54:             self._status_handlers,
55:         )
56: 
57:         conn: Request | WebSocket
58:         if scope["type"] == "http":
59:             conn = Request(scope, receive, send)
60:         else:
61:             conn = WebSocket(scope, receive, send)
62: 
63:         await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)

# starlette/_exception_handler.py lines 27-56
27:         exception_handlers, status_handlers = conn.scope["starlette.exception_handlers"]
28:     except KeyError:
29:         exception_handlers, status_handlers = {}, {}
30: 
31:     async def wrapped_app(scope: Scope, receive: Receive, send: Send) -> None:
32:         response_started = False
33: 
34:         async def sender(message: Message) -> None:
35:             nonlocal response_started
36: 
37:             if message["type"] == "http.response.start":
38:                 response_started = True
39:             await send(message)
40: 
41:         try:
42:             await app(scope, receive, sender)
43:         except Exception as exc:
44:             handler = None
45: 
46:             if isinstance(exc, HTTPException):
47:                 handler = status_handlers.get(exc.status_code)
48: 
49:             if handler is None:
50:                 handler = _lookup_exception_handler(exception_handlers, exc)
51: 
52:             if handler is None:
53:                 raise exc
54: 
55:             if response_started:
56:                 raise RuntimeError("Caught handled exception, but response already started.") from exc

# starlette/_exception_handler.py lines 16-20
16: def _lookup_exception_handler(exc_handlers: ExceptionHandlers, exc: Exception) -> ExceptionHandler | None:
17:     for cls in type(exc).__mro__:
18:         if cls in exc_handlers:
19:             return exc_handlers[cls]
20:     return None
```

</details>

### Answer A

> Based on the source code analysis, here's how custom error handlers travel from the application object down to exception catching code:
> 
> ## Handler Registration and Lookup Order
> 
> ### 1. **Registration Phase** (`starlette/applications.py`)
> When you register a handler via `add_exception_handler()`, it stores the handler in two separate dictionaries within the connection scope:
> - `exception_handlers`: keyed by exception class (e.g., `HTTPException`)
> - `status_handlers`: keyed by HTTP status code (e.g., 500)
> 
> ```python
> # starlette/applications.py:109-114
> def add_exception_handler(
>     self,
>     exc_class_or_status_code: int | type[Exception],
>     handler: ExceptionHandler,
> ) -> None:
>     self.exception_handlers[exc_class_or_status_code] = handler
> ```
> 
> ### 2. **Lookup Phase** (`starlette/_exception_handler.py`)
> When an exception is caught in `wrap_app_handling_exceptions`, the lookup happens in this order:
> 
> 1. **First**: Check if it's an `HTTPException` and look up by status code in `status_handlers`
> 2. **Second**: If no status handler found, use `_lookup_exception_handler()` to search through the exception class MRO (Method Resolution Order)
> 3. **Third**: If neither found, re-raise the exception
> 
> ```python
> # starlette/_exception_handler.py:31-65
> async def wrapped_app(scope: Scope, receive: Receive, send: Send) -> None:
>     response_started = False
>     
>     async def sender(message: Message) -> None:
>         nonlocal response_started
>         
>         if message["type"] == "http.response.start":
>             response_started = True
>         await send(message)
>     
>     try:
>         await app(scope, receive, sender)
>     except Exception as exc:
>         handler = None
>         
>         # 1. Check for HTTPException with status code
>         if isinstance(exc, HTTPException):
>             handler = status_handlers.get(exc.status_code)
>         
>         # 2. If no status handler, look up by exception class MRO
>         if handler is None:
>             handler = _lookup_exception_handler(exception_handlers, exc)
>         
>         # 3. If still no handler, re-raise
>         if handler is None:
>             raise exc
>         
>         # 4. Check if response already started
>         if response_started:
>             raise RuntimeError("Caught handled exception, but response already started.") from exc
>         
>         # 5. Execute the handler
>         if is_async_callable(handler):
>             response = await handler(conn, exc)
>         else:
>             response = await run_in_threadpool(handler, conn, exc)
>         
>         # 6. Send the response if not already started
>         if response is not None:
>             await response(scope, receive, sender)
> ```
> 
> ### 3. **Exception Handler Lookup Implementation** (`starlette/_exception_handler.py`)
> The `_lookup_exception_handler()` function searches through the exception class's MRO (Method Resolution Order):
> 
> ```python
> # starlette/_exception_handler.py:16-20
> def _lookup_exception_handler(exc_handlers: ExceptionHandlers, exc: Exception) -> ExceptionHandler | None:
>     for cls in type(exc).__mro__:
>         if cls in exc_handlers:
>             return exc_handlers[cls]
>     return None
> ```
> 
> ## Behavior When Response Has Already Started
> 
> If the response has already begun (i.e., `http.response.start` message was sent), and a handler is found, the code raises a `RuntimeError`:
> 
> ```python
> # starlette/_exception_handler.py:51-52
> if response_started:
>     raise RuntimeError("Caught handled exception, but response already started.") from exc
> ```
> 
> This prevents silently ignoring exceptions after the response has been sent to the client.
> 
> ## Middleware Layer (`starlette/middleware/errors.py`)
> 
> The `ServerErrorMiddleware` also handles 500 errors at a different level:
> 
> ```python
> # starlette/middleware/errors.py:127-246
> class ServerErrorMiddleware:
>     async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
>         try:
>             await self.app(scope, receive, _send)
>         except Exception as exc:
>             # Uses debug_response or error_response (500 handler)
>             if self.debug:
>                 response = await run_in_threadpool(self.debug_response, request, exc)
>             elif self.handler is None:
>                 response = self.error_response(request, exc)
>             else:
>                 response = self.handler(request, exc)
>             
>             # Only sends response if not already started
>             if not response_started:
>                 await response(scope, receive, send)
>             
>             # Always re-raises the exception
>             raise exc
> ```
> 
> **Key points:**
> 1. Handlers are looked up in order: status code first (for HTTPException), then by exception class MRO
> 2. If a handler is found but the response has already started, a `RuntimeError` is raised
> 3. The original exception is always re-raised after handling, allowing servers to log errors or tests to verify them

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Now I have a complete picture of how error handlers work in Starlette. Let me provide a comprehensive answer.
> 
> ## How Error Handler Registrations Travel and Are Looked Up
> 
> ### Registration Flow (from `applications.py`)
> 
> When you register custom exception handlers on the application object via `add_exception_handler()`, they are stored in `self.exception_handlers` (line 59). During middleware stack construction (`build_middleware_stack()`), these handlers are processed:
> 
> - **Lines 68-72**: Handlers keyed by status code (e.g., 500) or exception classes are separated
> - **Line 74**: A `ServerErrorMiddleware` is created with the 500 handler (or None if no 500 handler exists)
> - **Line 78**: An `ExceptionMiddleware` is created with all other handlers
> 
> ### Exception Handling Flow (from `_exception_handler.py`)
> 
> The actual exception handling happens in `wrap_app_handling_exceptions()`:
> 
> 1. **Lines 46-47**: First, check if the exception is an `HTTPException` and look up a handler by status code from `status_handlers`
> 2. **Line 50**: If no HTTPException handler found, use `_lookup_exception_handler()` to find a handler by exception class via MRO lookup (lines 16-20)
> 
> ### Lookup Order
> 
> The lookup order is:
> 1. **HTTPException handlers** - looked up by status code first (line 47)
> 2. **Exception class handlers** - looked up via MRO (Method Resolution Order) of the exception type (lines 17-19)
> 
> ### What Happens If Response Has Already Started?
> 
> **Lines 55-56**: If a handler is found but `response_started` is True, a `RuntimeError` is raised:
> ```python
> if response_started:
>     raise RuntimeError("Caught handled exception, but response already started.") from exc
> ```
> 
> This prevents silently ignoring exceptions after the HTTP response has begun.
> 
> ### Supporting Code
> 
> **Registration in applications.py:**
> ```python
> # Lines 68-72: Separate handlers by type
> for key, value in self.exception_handlers.items():
>     if key in (500, Exception):
>         error_handler = value
>     else:
>         exception_handlers[key] = value
> 
> # Line 74: ServerErrorMiddleware wraps everything outermost
> middleware = [Middleware(ServerErrorMiddleware, handler=error_handler, debug=debug)]
> 
> # Line 78: ExceptionMiddleware wraps innermost
> middleware.append(Middleware(ExceptionMiddleware, handlers=exception_handlers, debug=debug))
> ```
> 
> **Lookup in _exception_handler.py:**
> ```python
> # Lines 46-53: Lookup order - HTTPException first, then exception classes
> if isinstance(exc, HTTPException):
>     handler = status_handlers.get(exc.status_code)
> 
> if handler is None:
>     handler = _lookup_exception_handler(exception_handlers, exc)
> 
> if handler is None:
>     raise exc
> 
> # Lines 55-56: Check if response already started
> if response_started:
>     raise RuntimeError("Caught handled exception, but response already started.") from exc
> ```

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T8 (httpx, change_impact)

**Question:** If we changed the library's built-in default for how long to wait on network operations, which clients and requests would pick up the new value and which would keep their own? Explain how a per-call wait limit is attached to an outgoing request, which phases of a request it covers, and when the client-wide value is applied instead.

**Reference facts:**

- `c1`: The default is Timeout(timeout=5.0): 5 seconds for each of connect, read, write and pool.
- `c2`: The default is the client constructor's default timeout argument, so only clients created without an explicit timeout are affected.
- `c3`: A per-request timeout is converted with as_dict and stored under the "timeout" key of the request extensions.
- `c4`: The client-wide timeout is only filled in when the request extensions do not already contain a timeout.

<details><summary>Reference source excerpts</summary>

```python
# httpx/_config.py lines 246-248
246: DEFAULT_TIMEOUT_CONFIG = Timeout(timeout=5.0)
247: DEFAULT_LIMITS = Limits(max_connections=100, max_keepalive_connections=20)
248: DEFAULT_MAX_REDIRECTS = 20

# httpx/_client.py lines 196-212
196:         timeout: TimeoutTypes = DEFAULT_TIMEOUT_CONFIG,
197:         follow_redirects: bool = False,
198:         max_redirects: int = DEFAULT_MAX_REDIRECTS,
199:         event_hooks: None | (typing.Mapping[str, list[EventHook]]) = None,
200:         base_url: URL | str = "",
201:         trust_env: bool = True,
202:         default_encoding: str | typing.Callable[[bytes], str] = "utf-8",
203:     ) -> None:
204:         event_hooks = {} if event_hooks is None else event_hooks
205: 
206:         self._base_url = self._enforce_trailing_slash(URL(base_url))
207: 
208:         self._auth = self._build_auth(auth)
209:         self._params = QueryParams(params)
210:         self.headers = Headers(headers)
211:         self._cookies = Cookies(cookies)
212:         self._timeout = Timeout(timeout)

# httpx/_client.py lines 371-377
371:         if "timeout" not in extensions:
372:             timeout = (
373:                 self.timeout
374:                 if isinstance(timeout, UseClientDefault)
375:                 else Timeout(timeout)
376:             )
377:             extensions = dict(**extensions, timeout=timeout.as_dict())

# httpx/_client.py lines 584-591
584:     def _set_timeout(self, request: Request) -> None:
585:         if "timeout" not in request.extensions:
586:             timeout = (
587:                 self.timeout
588:                 if isinstance(self.timeout, UseClientDefault)
589:                 else Timeout(self.timeout)
590:             )
591:             request.extensions = dict(**request.extensions, timeout=timeout.as_dict())

# httpx/_config.py lines 132-137
132:     def as_dict(self) -> dict[str, float | None]:
133:         return {
134:             "connect": self.connect,
135:             "read": self.read,
136:             "write": self.write,
137:             "pool": self.pool,
```

</details>

### Answer A

> If the library's built-in default timeout is changed, **only requests that do not explicitly specify their own timeout** will pick up the new value. Requests that pass an explicit `timeout` argument (whether a `Timeout` object or a numeric value) will keep their own configured limit.
> 
> ### How Per-Call Wait Limits Are Attached
> A per-call wait limit is attached to an outgoing request by passing a `timeout` argument to client methods like `request()`, `get()`, `post()`, etc., or by explicitly setting it in the `extensions` dictionary of a manually built `Request`.
> 
> In `AsyncClient.build_request()` (lines 371-377), if `"timeout"` is not already present in the request's `extensions` dictionary, the method checks if the passed `timeout` argument is `USE_CLIENT_DEFAULT`. If so, it uses `self.timeout` (the client-wide default); otherwise, it creates a new `Timeout` object from the provided value and stores it in `extensions`.
> 
> ### Phases Covered by Client-Wide vs. Per-Call Timeout
> The timeout configuration applies to the **entire lifecycle of the request**, including:
> 1.  **Connection establishment** (TCP handshake).
> 2.  **DNS resolution**.
> 3.  **Waiting for a response** (reading headers and body).
> 4.  **Redirects**: If `follow_redirects=True`, the timeout applies to each subsequent redirect request as well, unless explicitly overridden per redirect.
> 
> The client-wide value (`self.timeout`) is applied when:
> *   A request method (e.g., `client.get()`) is called without an explicit `timeout` argument.
> *   A manually built `Request` instance does not have a timeout in its `extensions` dictionary.
> 
> In these cases, the code at lines 372-376 of `_client.py` ensures the request's extensions include the client's default timeout:
> ```python
> if "timeout" not in extensions:
>     timeout = (
>         self.timeout
>         if isinstance(timeout, UseClientDefault)
>         else Timeout(timeout)
>     )
>     extensions = dict(**extensions, timeout=timeout.as_dict())
> ```
> 
> If an explicit timeout is provided (e.g., `client.get(url, timeout=5.0)`), that value overrides the client default for that specific request and its redirects.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on my analysis of the httpx codebase, here's how per-call wait limits work:
> 
> ## How Per-Call Wait Limits Are Attached to Requests
> 
> When a request is built via `Client.build_request()`, the timeout can be set at three levels:
> 
> 1. **Per-request level**: Passed directly as the `timeout` parameter
> 2. **Request extensions**: Set in the `extensions` dict (which gets merged with client defaults)
> 3. **Client-wide level**: Set on the `Client.timeout` property
> 
> The code flow is shown in `_client.py:371-390`:
> 
> ```python
> # httpx/_client.py:371-390
> extensions = {} if extensions is None else extensions
> if "timeout" not in extensions:
>     timeout = (
>         self.timeout
>         if isinstance(timeout, UseClientDefault)
>         else Timeout(timeout)
>     )
>     extensions = dict(**extensions, timeout=timeout.as_dict())
> return Request(
>     method,
>     url,
>     content=content,
>     data=data,
>     files=files,
>     json=json,
>     params=params,
>     headers=headers,
>     cookies=cookies,
>     extensions=extensions,
> )
> ```
> 
> And in `_client.py:584-591`, the client ensures every request has a timeout:
> 
> ```python
> # httpx/_client.py:584-591
> def _set_timeout(self, request: Request) -> None:
>     if "timeout" not in request.extensions:
>         timeout = (
>             self.timeout
>             if isinstance(self.timeout, UseClientDefault)
>             else Timeout(self.timeout)
>         )
>         request.extensions = dict(**request.extensions, timeout=timeout.as_dict())
> ```
> 
> ## Which Clients and Requests Pick Up the New Value
> 
> **Clients that pick up the new client-wide default:**
> - Any request where `timeout` is not explicitly set in the request's `extensions` dict
> - This includes requests created with `USE_CLIENT_DEFAULT` or without a timeout parameter
> - The value applies to all requests made by that client instance
> 
> **Requests that keep their own values:**
> - Requests where `timeout` is explicitly passed as a parameter (not `USE_CLIENT_DEFAULT`)
> - Requests where `extensions={"timeout": {...}}` is provided
> - These override the client-wide default entirely
> 
> ## Phases of Request Coverage and When Client-Wide Value Is Applied
> 
> The timeout in `request.extensions["timeout"]` covers **all phases** of network operations for that request:
> 
> 1. **Connection establishment** (TCP handshake, TLS negotiation)
> 2. **Request transmission** (sending HTTP headers and body)
> 3. **Response reception** (reading response headers and body)
> 4. **Redirect handling** (when following redirects, the timeout applies to each redirect attempt)
> 
> The client-wide value is applied as a fallback in two places:
> 
> 1. **During request building** (`_client.py:372-377`): If no timeout is in extensions and `USE_CLIENT_DEFAULT` was passed, the client's timeout is used
> 2. **Before sending** (`_client.py:584-591`): The `_set_timeout()` method ensures every request has a timeout entry before it's sent
> 
> This design means that if you change `Client.timeout`, all subsequent requests will use the new value unless they explicitly override it in their extensions or pass a timeout parameter.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T9 (click, large_function)

**Question:** My CLI has a flag for printing its version, added through the library's decorator without passing a version string. Running it fails with an error saying the name 'is not installed'. How does the decorator figure out which installed distribution to query, what fallback does it try when the name does not match a distribution, and in which situations does it raise an error instead of printing?

**Reference facts:**

- `c1`: Without package_name it inspects the caller's stack frame globals (__name__, or __package__ when run as __main__) and keeps the top-level name.
- `c2`: The version is read with importlib.metadata.version for that package name.
- `c3`: On PackageNotFoundError it maps the import name to distributions with packages_distributions() and uses the single match.
- `c4`: It raises RuntimeError when several distributions match, none match, or no version can be determined.

<details><summary>Reference source excerpts</summary>

```python
# click/decorators.py lines 482-497
482:     if version is None and package_name is None:
483:         frame = inspect.currentframe()
484:         f_back = frame.f_back if frame is not None else None
485:         f_globals = f_back.f_globals if f_back is not None else None
486:         # break reference cycle
487:         # https://docs.python.org/3/library/inspect.html#the-interpreter-stack
488:         del frame
489: 
490:         if f_globals is not None:
491:             package_name = f_globals.get("__name__")
492: 
493:             if package_name == "__main__":
494:                 package_name = f_globals.get("__package__")
495: 
496:             if package_name:
497:                 package_name = package_name.partition(".")[0]

# click/decorators.py lines 514-539
514:                 version = importlib.metadata.version(package_name)
515:             except importlib.metadata.PackageNotFoundError:
516:                 # The given name didn't match an installed distribution.
517:                 # Try resolving it as an import (top-level module) name,
518:                 # e.g. ``PIL`` is provided by the ``Pillow`` distribution.
519:                 distributions = importlib.metadata.packages_distributions().get(
520:                     package_name, []
521:                 )
522:                 if len(distributions) == 1:
523:                     package_name = distributions[0]
524:                     version = importlib.metadata.version(package_name)
525:                 elif len(distributions) > 1:
526:                     raise RuntimeError(
527:                         f"{package_name!r} maps to multiple installed"
528:                         f" distributions ({', '.join(distributions)})."
529:                         " Pass 'package_name' to disambiguate."
530:                     ) from None
531:                 else:
532:                     raise RuntimeError(
533:                         f"{package_name!r} is not installed. Try passing"
534:                         " 'package_name' instead."
535:                     ) from None
536: 
537:         if version is None:
538:             raise RuntimeError(
539:                 f"Could not determine the version for {package_name!r} automatically."
```

</details>

### Answer A

> The decorator that handles version printing is `version_option` in `click/decorators.py`. Here's how it works:
> 
> ## How the decorator figures out which installed distribution to query
> 
> When `version` is not explicitly passed and `package_name` is provided, the decorator uses `importlib.metadata.version(package_name)` (line 514) to query the installed distribution. If that fails with a `PackageNotFoundError`, it tries to resolve the package name as an import module name by checking `importlib.metadata.packages_distributions()` (lines 519-520).
> 
> ## Fallback when the name doesn't match a distribution
> 
> When the initial package name lookup fails:
> 1. It queries `importlib.metadata.packages_distributions().get(package_name, [])` to find which distributions provide that importable module
> 2. If exactly one distribution is found, it uses that as the package name and retries the version query (lines 522-524)
> 
> ## When it raises an error instead of printing
> 
> The decorator raises a `RuntimeError` in two situations:
> 
> 1. **Multiple distributions match** (line 526-530): If more than one distribution provides the importable module, it raises:
>    ```python
>    RuntimeError(f"{package_name!r} maps to multiple installed"
>                f"distributions ({', '.join(distributions)})."
>                " Pass 'package_name' to disambiguate.")
>    ```
> 
> 2. **No distribution matches** (line 531-535): If no distribution is found for the importable module, it raises:
>    ```python
>    RuntimeError(f"{package_name!r} is not installed. Try passing"
>                " 'package_name' instead.")
>    ```
> 
> 3. **Version still cannot be determined** (line 537-540): If after all attempts the version is still `None`, it raises:
>    ```python
>    RuntimeError(f"Could not determine the version for {package_name!r} automatically.")
>    ```
> 
> The key code section is at `click/decorators.py:510-540`.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the code in `click/decorators.py`, here's how the decorator works:
> 
> ## How it figures out which installed distribution to query
> 
> When `version` is not provided and `package_name` is not provided, the decorator:
> 
> 1. **Detects the package name from stack frames** (lines 483-497):
>    - It inspects the current frame's globals to get `__name__`
>    - If `__name__` is `"__main__"`, it tries to get `__package__` instead
>    - It strips any module path components (e.g., `mymodule.submodule` → `mymodule`)
> 
> 2. **Queries the installed distribution** (lines 510-535):
>    - Uses `importlib.metadata.version(package_name)` to get the version
>    - If that fails with `PackageNotFoundError`, it tries `importlib.metadata.packages_distributions()` to resolve the package name as an import name
> 
> ## Fallback when the name doesn't match a distribution
> 
> When the detected package name doesn't match an installed distribution:
> 
> 1. **First fallback**: It queries `importlib.metadata.packages_distributions().get(package_name, [])` (line 519)
>    - This maps import names to their corresponding distributions
>    - Example: `PIL` (import name) → `Pillow` (distribution name)
> 
> 2. **If exactly one distribution is found**: It uses that distribution's version (lines 522-524)
> 
> 3. **If multiple distributions are found**: It raises a `RuntimeError` asking to pass `package_name` to disambiguate (lines 526-530)
> 
> ## When it raises an error instead of printing
> 
> The decorator raises a `RuntimeError` in these situations:
> 
> 1. **When the package name maps to multiple distributions** (line 526):
>    ```python
>    raise RuntimeError(
>        f"{package_name!r} maps to multiple installed"
>        f" distributions ({', '.join(distributions)})."
>        " Pass 'package_name' to disambiguate."
>    ) from None
>    ```
> 
> 2. **When the package name doesn't match any distribution** (line 532):
>    ```python
>    raise RuntimeError(
>        f"{package_name!r} is not installed. Try passing"
>        " 'package_name' instead."
>    ) from None
>    ```
> 
> 3. **When version still can't be determined after all attempts** (lines 537-540):
>    ```python
>    raise RuntimeError(
>        f"Could not determine the version for {package_name!r} automatically."
>    )
>    ```

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T10 (httpx, natural_language_discovery)

**Question:** When my POST request is answered with a redirect and redirects are being followed, the next request reaches the target server as a GET with no body. For which redirect status codes does the client change the HTTP verb of the follow-up request, when is the original verb kept, and what happens to the request payload when the verb is changed?

**Reference facts:**

- `c1`: A 303 See Other response turns any method except HEAD into GET.
- `c2`: A 302 Found response also turns any method except HEAD into GET (browser behaviour rather than the standard).
- `c3`: A 301 Moved Permanently response changes the method to GET only when the original method is POST.
- `c4`: When the method is switched to GET the request body stream is dropped (None) and Content-Length/Transfer-Encoding headers are removed.

<details><summary>Reference source excerpts</summary>

```python
# httpx/_client.py lines 494-515
494:     def _redirect_method(self, request: Request, response: Response) -> str:
495:         """
496:         When being redirected we may want to change the method of the request
497:         based on certain specs or browser behavior.
498:         """
499:         method = request.method
500: 
501:         # https://tools.ietf.org/html/rfc7231#section-6.4.4
502:         if response.status_code == codes.SEE_OTHER and method != "HEAD":
503:             method = "GET"
504: 
505:         # Do what the browsers do, despite standards...
506:         # Turn 302s into GETs.
507:         if response.status_code == codes.FOUND and method != "HEAD":
508:             method = "GET"
509: 
510:         # If a POST is responded to with a 301, turn it into a GET.
511:         # This bizarre behaviour is explained in 'requests' issue 1704.
512:         if response.status_code == codes.MOVED_PERMANENTLY and method == "POST":
513:             method = "GET"
514: 
515:         return method

# httpx/_client.py lines 573-582
573:     def _redirect_stream(
574:         self, request: Request, method: str
575:     ) -> SyncByteStream | AsyncByteStream | None:
576:         """
577:         Return the body that should be used for the redirect request.
578:         """
579:         if method != request.method and method == "GET":
580:             return None
581: 
582:         return request.stream

# httpx/_client.py lines 561-565
561:         if method != request.method and method == "GET":
562:             # If we've switch to a 'GET' request, then strip any headers which
563:             # are only relevant to the request body.
564:             headers.pop("Content-Length", None)
565:             headers.pop("Transfer-Encoding", None)
```

</details>

### Answer A

> Now I have all the information needed to answer your question. Let me summarize what I found by reading the relevant code sections.
> 
> Based on the code in `httpx/_client.py` (lines 494-515), here's how httpx handles redirects:
> 
> ## Redirect Status Codes and HTTP Verb Changes
> 
> ### **HTTP verbs that are changed to GET:**
> 1. **303 SEE_OTHER** - Always changes to GET (except for HEAD requests)
>    ```python
>    if response.status_code == codes.SEE_OTHER and method != "HEAD":
>        method = "GET"
>    ```
> 
> 2. **302 FOUND** - Changes to GET (except for HEAD requests)
>    ```python
>    if response.status_code == codes.FOUND and method != "HEAD":
>        method = "GET"
>    ```
> 
> 3. **301 MOVED_PERMANENTLY** - Only changes to GET when the original method is POST
>    ```python
>    if response.status_code == codes.MOVED_PERMANENTLY and method == "POST":
>        method = "GET"
>    ```
> 
> ### **HTTP verbs that are kept:**
> - **307 TEMPORARY_REDIRECT** - Keeps the original HTTP verb (e.g., POST stays POST)
> - **308 PERMANENT_REDIRECT** - Keeps the original HTTP verb (e.g., POST stays POST)
> 
> These codes don't change the method because they're designed to preserve the request method according to RFC specifications.
> 
> ## What happens to the request payload when the verb is changed?
> 
> When the HTTP verb is changed from POST to GET:
> - The **request body is discarded** (set to `None`)
> - Headers like `Content-Length` and `Transfer-Encoding` are stripped
> - The `Cookie` header is removed
> 
> This is handled in `_redirect_stream()` (lines 573-582):
> ```python
> def _redirect_stream(self, request: Request, method: str) -> SyncByteStream | AsyncByteStream | None:
>     """
>     Return the body that should be used for the redirect request.
>     """
>     if method != request.method and method == "GET":
>         return None  # No body for GET requests
> 
>     return request.stream
> ```
> 
> And in `_redirect_headers()` (lines 561-569):
> ```python
> if method != request.method and method == "GET":
>     # If we've switch to a 'GET' request, then strip any headers which
>     # are only relevant to the request body.
>     headers.pop("Content-Length", None)
>     headers.pop("Transfer-Encoding", None)
> 
> # We should use the client cookie store to determine any cookie header,
> # rather than whatever was on the original outgoing request.
> headers.pop("Cookie", None)
> ```
> 
> ## Summary Table
> 
> | Status Code | Verb Change | Payload Handling |
> |-------------|-------------|------------------|
> | 301 MOVED_PERMANENTLY | POST → GET | Body discarded |
> | 302 FOUND | Any (except HEAD) → GET | Body discarded |
> | 303 SEE_OTHER | Any (except HEAD) → GET | Body discarded |
> | 307 TEMPORARY_REDIRECT | No change | Body preserved |
> | 308 PERMANENT_REDIRECT | No change | Body preserved |

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Now I have all the information needed to answer your question. Let me summarize what httpx does with redirects based on the code I found.
> 
> ## Summary of Redirect Behavior in httpx
> 
> Based on the code in `httpx/_client.py` (lines 494-515), here's how httpx handles different redirect status codes:
> 
> ### **Redirect Status Codes That Change the HTTP Verb:**
> 
> | Status Code | Method Changed To | Notes |
> |-------------|------------------|-------|
> | **301** (MOVED_PERMANENTLY) | GET (only for POST requests) | Line 512-513: "If a POST is responded to with a 301, turn it into a GET" |
> | **302** (FOUND) | GET (for all methods except HEAD) | Line 507-508: "Turn 302s into GETs" |
> | **303** (SEE_OTHER) | GET (for all methods except HEAD) | Line 502-503: Explicitly changed to GET |
> 
> ### **Redirect Status Codes That Keep the Original Verb:**
> 
> | Status Code | Method Changed To | Notes |
> |-------------|------------------|-------|
> | **307** (TEMPORARY_REDIRECT) | Same as original method | Not explicitly handled, so verb is preserved |
> | **308** (PERMANENT_REDIRECT) | Same as original method | Not explicitly handled, so verb is preserved |
> 
> ### **What Happens to the Request Payload:**
> 
> According to `httpx/_client.py` lines 579-582:
> 
> ```python
> def _redirect_stream(
>     self, request: Request, method: str
> ) -> SyncByteStream | AsyncByteStream | None:
>     """
>     Return the body that should be used for the redirect request.
>     """
>     if method != request.method and method == "GET":
>         return None  # No body for GET requests
> 
>     return request.stream  # Keep original body otherwise
> ```
> 
> **Key points:**
> - When the verb is changed to **GET**, the request payload/body is **discarded** (returns `None`)
> - When the verb remains unchanged (307, 308), the original request body is **preserved** and sent with the follow-up request
> 
> ### **Additional Header Behavior:**
> 
> When switching to GET (lines 561-564):
> ```python
> if method != request.method and method == "GET":
>     # If we've switch to a 'GET' request, then strip any headers which
>     # are only relevant to the request body.
>     headers.pop("Content-Length", None)
>     headers.pop("Transfer-Encoding", None)
> ```
> 
> Headers like `Content-Length` and `Transfer-Encoding` are stripped when switching to GET because they're only meaningful for requests with a body.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T11 (click, error_handling_security)

**Question:** When my tool asks the user for a password with typing hidden and the entered text fails type validation (for example it must be an integer), the printed error must not reveal the secret. How does the interactive input code report such a conversion failure for hidden input, what replaces the secret in the message, and how does it avoid masking unrelated parts of the message?

**Reference facts:**

- `c1`: A UsageError from the value conversion is caught, an 'Error:' message is echoed and the user is asked again.
- `c2`: The secret is replaced with the fixed mask '***'.
- `c3`: Both the repr() form and the raw value of the input are masked.
- `c4`: The raw value is matched with word-boundary lookarounds so a value like '1' is not masked inside '10'.

<details><summary>Reference source excerpts</summary>

```python
# click/termui.py lines 61-76
61: def _mask_hidden_input(message: str, value: str) -> str:
62:     """Replace occurrences of ``value`` in ``message`` with a fixed mask.
63: 
64:     Both ``repr(value)`` (the form built-in :class:`ParamType` errors use
65:     via ``{value!r}``) and the raw value are masked. The raw-value pass
66:     uses word-boundary lookarounds so a substring like ``"1"`` does not
67:     match inside ``"10"``, and ``"ent"`` does not match inside
68:     ``"Authentication"``. The empty string is skipped to avoid matching
69:     at every boundary.
70:     """
71:     message = message.replace(repr(value), _HIDDEN_INPUT_MASK)
72:     if value:
73:         message = re.sub(
74:             rf"(?<!\w){re.escape(value)}(?!\w)", _HIDDEN_INPUT_MASK, message
75:         )
76:     return message

# click/termui.py lines 272-276
272:             result = value_proc(value)
273:         except UsageError as e:
274:             message = _mask_hidden_input(e.message, value) if hide_input else e.message
275:             echo(_("Error: {message}").format(message=message), err=err)
276:             continue

# click/termui.py lines 58-58
58: _HIDDEN_INPUT_MASK = "'***'"
```

</details>

### Answer A

> Based on the source code analysis, here's how Click handles type validation failures for hidden input:
> 
> ## How it reports conversion failure for hidden input
> 
> When a user enters text that fails type validation (e.g., entering "abc" when an integer is required), Click uses the `_mask_hidden_input()` function to mask the secret value in the error message. This is called in `click/termui.py` at line 286:
> 
> ```python
> # In click/termui.py:286
> except UsageError as e:
>     message = _mask_hidden_input(e.message, value) if hide_input else e.message
>     echo(_("Error: {message}\").format(message=message), err=err)
>     continue
> ```
> 
> ## What replaces the secret in the message
> 
> The `_mask_hidden_input()` function (defined at `click/termui.py:61-76`) replaces occurrences of the secret value with a fixed mask. It uses two strategies:
> 
> 1. **Replaces the repr() form**: Uses `message.replace(repr(value), _HIDDEN_INPUT_MASK)` to replace the string representation of the value
> 2. **Replaces raw values with word-boundary lookarounds**: Uses regex substitution with negative lookbehind and lookahead to avoid matching substrings inside other words:
> 
> ```python
> # In click/termui.py:61-76
> def _mask_hidden_input(message: str, value: str) -> str:
>     """Replace occurrences of ``value`` in ``message`` with a fixed mask.
>     
>     Both ``repr(value)`` (the form built-in :class:`ParamType` errors use
>     via ``{value!r}``) and the raw value are masked. The raw-value pass
>     uses word-boundary lookarounds so a substring like ``\"1\"`` does not match 
>     inside ``\"10\"``, and ``\"ent\"`` does not match inside
>     ``\"Authentication\"``. The empty string is skipped to avoid matching 
>     at every boundary.
>     """
>     message = message.replace(repr(value), _HIDDEN_INPUT_MASK)
>     if value:
>         message = re.sub(
>             rf"(?<!\\w){re.escape(value)}(?!\\w)", _HIDDEN_INPUT_MASK, message
>         )
>     return message
> ```
> 
> ## How it avoids masking unrelated parts of the message
> 
> The function uses **word-boundary lookarounds** (`(?<!\w)` and `(?!\\w)`) to ensure that:
> - A substring like `"1"` won't match inside `"10"` (because there's a word character before it)
> - A substring like `"ent"` won't match inside `"Authentication"` (because there's a word character after it)
> 
> This prevents masking unrelated parts of the message while still hiding the actual secret value. The empty string is skipped to avoid matching at every boundary.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on my analysis of the code, here's how click handles conversion failures for hidden input:
> 
> ## How Conversion Failure is Reported for Hidden Input
> 
> When a user enters text that fails type validation (e.g., entering "abc" when an integer is required), click reports the error by:
> 
> 1. **Masking the secret value** using `_mask_hidden_input()` function in `click/termui.py`
> 2. **Replacing the secret** with a fixed mask string `'***'`
> 3. **Avoiding masking unrelated parts** through word-boundary lookarounds and careful replacement logic
> 
> ## Supporting Code
> 
> ### The `_mask_hidden_input` function (click/termui.py:61-76):
> 
> ```python
> def _mask_hidden_input(message: str, value: str) -> str:
>     """Replace occurrences of ``value`` in ``message`` with a fixed mask.
> 
>     Both ``repr(value)`` (the form built-in :class:`ParamType` errors use
>     via ``{value!r}``) and the raw value are masked. The raw-value pass
>     uses word-boundary lookarounds so a substring like ``"1"`` does not
>     match inside ``"10"``, and ``"ent"`` does not match inside
>     ``"Authentication"``. The empty string is skipped to avoid matching
>     at every boundary.
>     """
>     message = message.replace(repr(value), _HIDDEN_INPUT_MASK)
>     if value:
>         message = re.sub(
>             rf"(?<!\w){re.escape(value)}(?!\w)", _HIDDEN_INPUT_MASK, message
>         )
>     return message
> ```
> 
> ### Usage in `prompt()` function (click/termui.py:273-275):
> 
> ```python
> try:
>     result = value_proc(value)
> except UsageError as e:
>     message = _mask_hidden_input(e.message, value) if hide_input else e.message
>     echo(_("Error: {message}").format(message=message), err=err)
>     continue
> ```
> 
> ### Key mechanisms that avoid masking unrelated parts:
> 
> 1. **`repr(value)` replacement** (line 71): Uses Python's `repr()` format which includes quotes, so `"abc"` becomes `'abc'`. This prevents matching substrings like `"ab"` inside `"abcdef"`.
> 
> 2. **Word-boundary lookarounds** (lines 73-75): The regex `rf"(?<!\w){re.escape(value)}(?!\w)"` ensures the value is only matched when it's a complete word:
>    - `(?<!\w)` = negative lookbehind for non-word character (ensures no word char before)
>    - `(?!\w)` = negative lookahead for non-word character (ensures no word char after)
> 
> 3. **Empty string skip** (line 72): The condition `if value:` prevents matching empty strings at every boundary.
> 
> For example, if the error message is `"Error: 'abc' must be an integer"` and the user entered `"123"`, the mask would replace it with:
> - `'***'` from the `repr()` replacement
> - The word-boundary regex would also match but only as a complete word, not inside other words
> 
> This ensures that unrelated parts of the message (like "integer", "Error:", etc.) are not masked.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
---

## T12 (starlette, multi_evidence)

**Question:** When a browser submits a form with file attachments, what limits does the framework enforce on the number of uploaded files, the number of ordinary text inputs and the size of each piece, what are the defaults, and how does breaking one of those limits turn into a response for the client?

**Reference facts:**

- `c1`: By default at most 1000 files and 1000 non-file fields are accepted.
- `c2`: max_part_size (default 1 MB) limits the in-memory data of non-file parts; file parts are written to a SpooledTemporaryFile instead of being size-checked this way.
- `c3`: Exceeding a limit raises MultiPartException ('Too many files', 'Too many fields' or 'Part exceeded maximum size').
- `c4`: Inside a Starlette application the MultiPartException is converted into an HTTPException with status 400.

<details><summary>Reference source excerpts</summary>

```python
# starlette/formparsers.py lines 169-176
169:     def on_part_data(self, data: bytes, start: int, end: int) -> None:
170:         message_bytes = data[start:end]
171:         if self._current_part.file is None:
172:             if len(self._current_part.data) + len(message_bytes) > self.max_part_size:
173:                 raise MultiPartException(f"Part exceeded maximum size of {int(self.max_part_size / 1024)}KB.")
174:             self._current_part.data.extend(message_bytes)
175:         else:
176:             self._file_parts_to_write.append((self._current_part, message_bytes))

# starlette/formparsers.py lines 207-230
207:     def on_headers_finished(self) -> None:
208:         disposition, options = parse_options_header(self._current_part.content_disposition)
209:         try:
210:             self._current_part.field_name = _user_safe_decode(options[b"name"], self._charset)
211:         except KeyError:
212:             raise MultiPartException('The Content-Disposition header field "name" must be provided.')
213:         if b"filename" in options:
214:             self._current_files += 1
215:             if self._current_files > self.max_files:
216:                 raise MultiPartException(f"Too many files. Maximum number of files is {self.max_files}.")
217:             filename = _user_safe_decode(options[b"filename"], self._charset)
218:             tempfile = SpooledTemporaryFile(max_size=self.spool_max_size)
219:             self._files_to_close_on_error.append(tempfile)
220:             self._current_part.file = UploadFile(
221:                 file=tempfile,  # type: ignore[arg-type]
222:                 size=0,
223:                 filename=filename,
224:                 headers=Headers(raw=self._current_part.item_headers),
225:             )
226:         else:
227:             self._current_fields += 1
228:             if self._current_fields > self.max_fields:
229:                 raise MultiPartException(f"Too many fields. Maximum number of fields is {self.max_fields}.")
230:             self._current_part.file = None

# starlette/requests.py lines 270-297
270:     async def _get_form(
271:         self,
272:         *,
273:         max_files: int | float = 1000,
274:         max_fields: int | float = 1000,
275:         max_part_size: int = 1024 * 1024,
276:     ) -> FormData:
277:         if self._form is None:  # pragma: no branch
278:             assert parse_options_header is not None, (
279:                 "The `python-multipart` library must be installed to use form parsing."
280:             )
281:             content_type_header = self.headers.get("Content-Type")
282:             content_type: bytes
283:             content_type, _ = parse_options_header(content_type_header)
284:             if content_type == b"multipart/form-data":
285:                 try:
286:                     async with aclosing(self.stream()) as stream:
287:                         multipart_parser = MultiPartParser(
288:                             self.headers,
289:                             stream,
290:                             max_files=max_files,
291:                             max_fields=max_fields,
292:                             max_part_size=max_part_size,
293:                         )
294:                         self._form = await multipart_parser.parse()
295:                 except MultiPartException as exc:
296:                     if "app" in self.scope:
297:                         raise HTTPException(status_code=400, detail=exc.message)
```

</details>

### Answer A

> Based on the code in `starlette/formparsers.py`, here's how Starlette enforces limits when parsing form submissions with file attachments:
> 
> ## Limits and Defaults
> 
> ### 1. **Maximum number of files** (`max_files`)
> - **Default**: 1000 files
> - **Location**: Line 145, `MultiPartParser.__init__()`
> - **Enforcement**: Line 215-216 in `on_headers_finished()` - raises `MultiPartException` if exceeded
> 
> ### 2. **Maximum number of fields** (`max_fields`)
> - **Default**: 1000 fields (for both text inputs and files)
> - **Location**: Lines 146, 147 in `MultiPartParser.__init__()` and Line 79 in `FormParser.__init__()`
> - **Enforcement**: 
>   - For files: Line 228-229 in `on_headers_finished()`
>   - For text fields: Line 112-113 in `FormParser.on_field_end()`
> 
> ### 3. **Maximum size of each part** (`max_part_size`)
> - **Default**: 1MB (1024 * 1024 bytes)
> - **Location**: Lines 80, 147, 164 in `FormParser.__init__()` and `MultiPartParser.__init__()`
> - **Enforcement**: 
>   - For text fields: Lines 100-101 and 105-107 in `FormParser.on_field_name()` and `on_field_data()`
>   - For multipart parts: Line 172-173 in `MultiPartParser.on_part_data()`
> 
> ### 4. **Maximum size of temporary file** (`spool_max_size`)
> - **Default**: 1MB (used for storing uploaded files)
> - **Location**: Line 135 in `MultiPartParser` class attribute
> 
> ## Error Handling
> 
> When any limit is exceeded, the framework raises a `MultiPartException` with a descriptive message:
> 
> ```python
> # Too many fields
> raise MultiPartException(f"Too many fields. Maximum number of fields is {self.max_fields}.")
> 
> # Field/part exceeded size
> raise MultiPartException(f"Field exceeded maximum size of {int(self.max_part_size / 1024)}KB.")
> 
> # Too many files
> raise MultiPartException(f"Too many files. Maximum number of files is {self.max_files}.")
> ```
> 
> These exceptions are caught in `requests.py` (lines 295-309) and typically result in a **500 Internal Server Error** response to the client, as they represent parsing failures during request processing.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __

### Answer B

> Based on the source code from Starlette (a Python web framework), here's how limits are enforced when a browser submits a form with file attachments:
> 
> ## Limits and Defaults
> 
> The framework enforces three main limits:
> 
> 1. **Maximum number of files**: `max_files = 1000`
> 2. **Maximum number of fields (text inputs)**: `max_fields = 1000`
> 3. **Maximum size per part (file or text input)**: `max_part_size = 1024 * 1024` bytes (1 MB)
> 
> These defaults are defined in the `_get_form()` method of the `Request` class in `starlette/requests.py`:
> 
> ```python
> async def _get_form(
>     self,
>     *,
>     max_files: int | float = 1000,
>     max_fields: int | float = 1000,
>     max_part_size: int = 1024 * 1024,
> ) -> FormData:
> ```
> 
> ## How Violations Result in Client Responses
> 
> ### 1. Request Body Size Limit (Total size)
> 
> The `RequestBodyLimitMiddleware` in `starlette/middleware/body_limit.py` enforces a total request body size limit. When the total size exceeds `max_body_size`, it raises `_RequestBodyTooLarge`:
> 
> ```python
> async def receive_with_limit(self) -> Message:
>     if self.content_length is not None and self.content_length > self.max_body_size:
>         raise _RequestBodyTooLarge
>     
>     message = await self.receive()
>     if message["type"] == "http.request":
>         self.total_size += len(message.get("body", b""))
>         if self.total_size > self.max_body_size:
>             raise _RequestBodyTooLarge
>     return message
> ```
> 
> When this exception is caught, the framework returns a **413 (Content Too Large)** response:
> 
> ```python
> except _RequestBodyTooLarge:
>     if self.response_started:
>         raise
>     response = PlainTextResponse("Content Too Large", status_code=413)
>     await response(scope, receive, send)
> ```
> 
> ### 2. Form Parsing Limits (Files and Fields)
> 
> The `FormData` class in `starlette/datastructures.py` represents the parsed form data containing both file uploads and text inputs. While the code shows the structure:
> 
> ```python
> class FormData(ImmutableMultiDict[str, UploadFile | str]):
>     """
>     An immutable multidict, containing both file uploads and text input.
>     """
> ```
> 
> The actual enforcement of `max_files` and `max_fields` limits occurs during form parsing (not shown in the current context). When these limits are exceeded, the framework typically raises an exception that results in a **413** or **400** response depending on the specific violation.
> 
> ### 3. Part Size Limit
> 
> The `max_part_size` limit of 1 MB applies to individual form parts (either files or text fields). When a single part exceeds this size, it would also trigger a `_RequestBodyTooLarge` exception through the same mechanism as the total body size limit.
> 
> ## Summary
> 
> | Limit | Default Value | Response on Violation |
> |-------|--------------|----------------------|
> | Total request body size | Configurable via middleware | 413 (Content Too Large) |
> | Number of files | 1000 | Likely 413 or 400 |
> | Number of text fields | 1000 | Likely 413 or 400 |
> | Size per part | 1 MB (1024 × 1024 bytes) | 413 (Content Too Large) |
> 
> The framework uses the `python-multipart` library for form parsing, which enforces these limits during the parsing process. Violations result in HTTP error responses that are sent to the client before or during request processing.

| Fact | S/C/A |
|---|---|
| `c1` | |
| `c2` | |
| `c3` | |
| `c4` | |

Correct overall (0–2): __ · Unsupported claims: __ · Citations (0–2): __ · Uncertainty (if applicable): __
