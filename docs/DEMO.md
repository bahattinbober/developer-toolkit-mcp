# Demo: what it shows and what the correct answer is

`scripts/demo.py` builds a small synthetic shop repository (about 60 lines of
Python), starts the real MCP server over stdio and answers one question in
two ways:

- **native**: four bounded calls (`search_code` and `extract_source`), the
  way a grep-and-read agent would gather evidence;
- **context**: one `get_task_context` call.

```bash
uv run python scripts/demo.py                       # retrieval only, deterministic
uv run python scripts/demo.py --model qwen3.5:4b    # also asks a local Ollama model
```

Question:

> When a card payment fails, how many times is it retried, how long does it
> wait between attempts, and which failures are never retried?

## Ground truth

The ground truth comes from the code (`shop/payments/retry.py` and
`shop/payments/gateway.py` as the demo writes them). It was checked by
running `charge_with_retry` against a fake gateway with a recording `sleep`.
That check ran once, by hand, during Stage 37 review; it is not part of the
script.

| Scenario | Gateway calls | Sleeps | Result |
|---|---|---|---|
| Every attempt fails transiently | 4 | 0.5 s, 1 s, 2 s | last `GatewayError` raised |
| First response is a decline | 1 | none | `GatewayError` raised |
| Two transient failures, then success | 3 | 0.5 s, 1 s | charge id |
| A non-`GatewayError` exception (e.g. `ConnectionError`) | 1 | none | raised |

So the correct answer is:

- **At most 4 attempts in total:** the first attempt plus up to **3
  retries**. `MAX_ATTEMPTS = 4` is at line 7 of `retry.py`, and the loop is
  `range(1, MAX_ATTEMPTS + 1)`.
- **Backoff** is `min(0.5 * 2 ** (attempt - 1), 8.0)` (line 13). The waits
  are therefore 0.5 s, 1 s and 2 s. The 8 s cap is never reached with 4
  attempts, and there is no wait after the last attempt.
- **Never retried:**
  - declines, i.e. the codes in `DECLINE_CODES` (`card_declined`,
    `insufficient_funds`, `stolen_card`; `gateway.py` line 12), which
    `classify` marks `transient=False` (line 17);
  - any exception that is not a `GatewayError`, because only `GatewayError`
    is caught (line 24).
- The last transient failure is re-raised (line 25).

## Recorded run (2026-12-28, `qwen3.5:4b`)

Verbatim output: `benchmarks/results/stage35/demo-output-20261228.txt`. The
model answers below are summarized, not rewritten; the file holds the exact
text.

**Retrieval**

- `get_task_context` (RRF) put `charge_with_retry`, `backoff`,
  `GatewayError` and `classify` first, in 1 call and 4 545 characters.
- The native path used 4 calls and 4 034 characters.
- On a repository this small there is no character saving; the benefit
  measured in the benchmarks comes from larger repositories.
- The context package does **not** contain `MAX_ATTEMPTS = 4` or
  `DECLINE_CODES`, because module-level assignments are not indexed. This is
  a known limitation.

**Native-evidence answer**

| Part of the answer | Verdict |
|---|---|
| "retried up to 4 times (for a total of 5 attempts)" | **wrong**: 3 retries, 4 attempts |
| Backoff 0.5 s doubling, capped at 8 s | correct; it does not say that the cap is never reached |
| Declines not retried; the three decline codes listed | correct |
| Non-`GatewayError` exceptions not retried | missing |
| Line citations | partly wrong: it cites line 10 for `MAX_ATTEMPTS` (actual 7), line 11 for `BASE_DELAY_SECONDS` (actual 8) and lines 16–18 for `DECLINE_CODES` (actual 12) |

**Context-evidence answer**

| Part of the answer | Verdict |
|---|---|
| "attempts the charge once initially and retries up to `MAX_ATTEMPTS` additional times" | **wrong**: `MAX_ATTEMPTS` is the total number of attempts. It gives no number, because the constant was not in the package. |
| Backoff 0.5 s doubling, capped at 8 s | correct; same caveat as above |
| Non-transient (decline) failures raised immediately | correct; the codes are not listed |
| Non-`GatewayError` exceptions not retried | missing |
| Line citations | mostly wrong: it cites line 16 for the loop (actual 21), line 12 for the backoff return (actual 13) and line 29 for the raise condition (actual 25) |

## What to take from it

- The demo shows that retrieval works: one call returned the right functions
  first, with file and line provenance.
- It does **not** show that the toolkit makes a 4B model answer correctly.
  Both answers misread the retry count, and both cite wrong line numbers.
- Token savings are not demonstrated here; see `docs/BENCHMARKS.md` for the
  measured comparisons and their limits.
