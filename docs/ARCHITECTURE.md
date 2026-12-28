# Architecture

This document explains how a query moves through Raziel Relay LLM: the
LangGraph pipeline, how the router decides which stages run, and how
responses are signed.

> **Naming note.** The code still carries names from an earlier experimental
> phase (`sefer_context`, `claude_enhancement`).
> These names no longer match what the code does. Every stage now runs on an
> OpenAI-compatible free provider (Groq, OpenRouter, Gemini free tier or
> Ollama) chosen in `.env`. This document uses the **stage names** (context,
> response, review) and shows the legacy identifier in parentheses where you
> will meet it in the code.

## Overview

```
                 POST /ask  (core/server.py)
                        │
                        ▼
              ┌───────────────────┐
              │ Router            │  core/router.py
              │ route_query()     │  → which stages to run
              └─────────┬─────────┘
                        │ RoutingDecision
                        ▼
              ┌───────────────────┐
              │ RazielLogic       │  core/logic.py
              │ .process()        │  LangGraph pipeline
              │                   │
              │  context          │
              │     ↓             │
              │  response         │
              │     ↓             │
              │  review           │
              │     ↓             │
              │  check            │
              └─────────┬─────────┘
                        │ final response text
                        ▼
              ┌───────────────────┐
              │ RazielSecurity    │  core/security.py
              │ sign + self-verify│  RSA-4096 / PSS / SHA-256
              └─────────┬─────────┘
                        ▼
                  JSON response
```

| Layer | File | Responsibility |
|---|---|---|
| HTTP API | `core/server.py` | Validates the request, calls the router, runs the pipeline, signs the answer |
| Router | `core/router.py` | Classifies the query and returns a `RoutingDecision` |
| Pipeline | `core/logic.py` | LangGraph graph with four nodes |
| Providers | `adapters/free_llm.py` | Builds one chat model per stage from environment variables |
| Signing | `core/security.py` | RSA-4096 key management, sign and verify |

## The pipeline

The pipeline lives in `RazielLogic` (`core/logic.py`). It is a LangGraph
`StateGraph` with four nodes connected in a straight line. The graph is built
in `_build_workflow()` and compiled with an in-memory checkpointer
(`MemorySaver`).

```
extract_context → construct_response → enhance_with_claude → verify_mandate → END
   (context)          (response)             (review)            (check)
```

### Shared state

All nodes read and write one `RazielState` dictionary:

| Field | Written by | Meaning |
|---|---|---|
| `user_input` | `process()` | The user's question |
| `sefer_context` | context | Short analysis of the question |
| `final_response` | response, then review | The answer returned to the user |
| `claude_enhancement` | review | The reviewer's verdict (`APPROVED`, a note, or a failure message) |
| `mandate_check` | check | `COMPLIANT: ...` or `FAILED: ...` |
| `timestamp` | check | ISO timestamp of when the check ran |
| `messages` | (unused) | Reserved, always an empty list |

### Stage 1: context (`extract_context`)

Method: `_extract_sefer_context`.

The context stage asks a model to analyse the question *before* it is
answered. The prompt asks for at most four bullet points: the domain, the key
concepts and formulas, and any ambiguity or common misconception. It tells the
model not to answer the question and not to invent data.

- The result is stored in `sefer_context`.
- If the stage is skipped (see [Skip flags](#skip-flags)) or its model is
  unavailable, `sefer_context` is set to `"Context stage skipped or unavailable"`.
- If the model call raises, the error is logged and `sefer_context` becomes
  `"Context analysis unavailable."`. The pipeline continues.
- The node is wrapped in `retry_with_exponential_backoff` (3 attempts, 1 s
  initial delay, doubling). Because the node catches its own exceptions, the
  retry only triggers for errors raised outside the `try` block.

### Stage 2: response (`construct_response`)

Method: `_construct_response`.

The response stage builds the answer. Its prompt contains the user question and
the preliminary analysis from stage 1, marked as "may be incomplete; use it only
if it is correct". The rules in the prompt: answer in the user's language, start
with the answer, be accurate, say so when uncertain, match the length to the
question, keep a neutral professional tone, and write formulas in LaTeX
(`$...$` inline, `$$...$$` displayed).

The answer language is detected on the server by `detect_language()` in
`core/language.py` (Unicode script ranges for Japanese, Chinese, Korean, Russian
and Arabic; common function words for Spanish, English, German, Portuguese,
French and Italian) and named explicitly in the response and review prompts,
because the stage 1 analysis is in English and small models tend to follow it.
When the detector is unsure it falls back to "the same language as the user's
question".

Model selection:

1. Normal case: use the response model (`self.gpt4o`).
2. If the router skipped this stage, or the response model is unavailable: fall
   back to the **context model** (`self.gemini`) to write the answer.
3. If neither model exists: `final_response` is set to an error message telling
   the user to check the provider settings in `.env`.

If the model call raises, `final_response` becomes
`"Sorry, the response could not be generated. Please try again."`.
This node has the same retry decorator as stage 1.

### Stage 3: review (`enhance_with_claude`)

Method: `_enhance_with_claude`.

The review stage is optional. A reviewer model checks the answer for factual
errors and important omissions. It must reply in one of two ways:

- exactly `APPROVED`, or
- a brief correction (1 to 2 sentences) starting with `Note:`.

If the reply is anything other than an approval (matched case-insensitively,
ignoring punctuation and Markdown, across common misspellings and translations
such as `APPROVED`, `APROVED`, `APROBADO`, `APROVADO`, `GENEHMIGT`, and `OK`),
the note is **appended** to `final_response` after a blank line. The answer is
never rewritten, only extended. The review model is built with `max_tokens=1024`
so reasoning models have room to think; the prompt keeps notes short. Complete leading `<think>...</think>` blocks are ignored
when identifying approvals; a small allowlist accepts suffixes such as
`looks good` and `no issues found`. Replies with substantive corrections are
still appended.

The stage passes through unchanged (and records
`"Claude unavailable - using base response"`) when review is disabled with
`enable_claude=False`, when the review model could not be built, or when the
router skipped it. If the review call fails, the failure is recorded in
`claude_enhancement` and the original answer is kept. A broken reviewer never
breaks a request.

### Stage 4: check (`verify_mandate`)

Method: `_verify_mandate_compliance`.

A final, deliberately simple check. If `final_response` is empty or only
whitespace, `mandate_check` is `FAILED: Empty response violates clarity principle`.
Otherwise it is `COMPLIANT: Response meets Master Mandate standards`. The node
also stamps `timestamp`. It does not modify the answer and it does not stop the
request: a `FAILED` check is reported to the client but the response is still
returned and signed.

### Skip flags

`process(user_input, skip_context, skip_response, skip_review)` receives the
router's decision as three booleans. They are applied for the duration of one
call and restored in a `finally` block:

| Flag | Effect |
|---|---|
| `skip_context` (context) | `_skip_context = True`: stage 1 writes the "skipped" placeholder |
| `skip_response` (response) | `_skip_response = True`: stage 2 answers with the context model instead |
| `skip_review` (review) | `claude_available = False` temporarily: stage 3 passes through |

The nodes are never removed from the graph. Skipping means the node runs and
exits early, so the graph shape is the same for every request.

> **Concurrency caveat.** The skip flags are stored on the shared
> `RazielLogic` instance and the graph uses one fixed `thread_id`
> (`raziel_main`). Two requests handled at the same time can overwrite each
> other's flags. Treat the pipeline as single-request-at-a-time until this is
> reworked.

### Error handling

`process()` wraps the whole graph run. On an unhandled exception it returns a
result with `status: "error"`, `mandate_check: "FAILED"` and an apology message
instead of raising. On success, `status` is `"success"`.

## How the router chooses stages

The router (`core/router.py`) decides, per query, how much of the pipeline to
use. It is a plain keyword and pattern classifier: no model is called, so
routing costs nothing. The server calls `route_query(message, tier)` first and
passes the result to `process()`.

### Step 1: classify

`IntelligentRouter.classify_query()` lowercases the text and counts keyword
matches in three lists, then checks for code patterns:

| Signal | Source |
|---|---|
| Simple keywords | `SIMPLE_KEYWORDS`: greetings, thanks, `help` |
| Technical keywords | `TECHNICAL_KEYWORDS`: software terms (algorithm, code, SQL, API, system, analysis) and power and mechanical engineering terms (turbine, generator, power factor, reactive, voltage, compressor, efficiency...) in Spanish, English, German, Japanese and Chinese |
| Mystical keywords | `MYSTICAL_KEYWORDS`: `sefer`, `raziel`, `kabbalah`, `wisdom`, `meditation`, etc. |
| Code patterns | `CODE_PATTERNS`: regexes for `def x`, `class x`, `import x`, `function x`, `const x =`, `let x =`, HTML tags, `{ key:` |

Matching is a case-insensitive **substring** test, not a word match, so short
keywords such as `hi` or `api` can match inside longer words. Keyword lists are
mostly Spanish and English, with engineering terms also in German, Japanese and
Chinese.

Word counts (rules 4 and 5) treat two Japanese, Chinese or Korean characters as
one word, because those scripts do not separate words with spaces; otherwise a
whole sentence would count as one word and always be `SIMPLE`.

The first rule that matches wins, checked in this order:

| # | Condition | Complexity |
|---|---|---|
| 1 | At least 1 mystical keyword | `MYSTICAL` |
| 2 | Code pattern found, or 2+ technical keywords | `COMPLEX` |
| 3 | Exactly 1 technical keyword | `MODERATE` |
| 4 | Any simple keyword, or 5 words or fewer | `SIMPLE` |
| 5 | More than 20 words | `MODERATE` |
| 6 | Anything else | `SIMPLE` |

Because mystical is checked first, a query containing both `wisdom` and code is
still `MYSTICAL`. Note also that rule 4 runs before rule 5: a long question with
a single greeting word such as `help` is `SIMPLE`.

### Step 2: choose stages

`make_routing_decision()` maps the complexity to a `RoutingDecision`:

| Complexity | Context | Response | Review | Tier in decision |
|---|---|---|---|---|
| `SIMPLE` | yes | no | no | `free` |
| `MODERATE` | yes | yes | no | the caller's tier |
| `COMPLEX` | yes | yes | no | `premium` |
| `MYSTICAL` | yes | yes | yes | `premium` |

The columns map to the stage fields `use_context`, `use_response` and `use_review`.

Two things worth knowing:

- For `SIMPLE` queries the response stage is skipped, so the **context model
  writes the final answer** (see stage 2 above). The cheap model answers
  directly.
- `force_claude=True` turns the review stage on for every complexity; it exists
  for testing.

### Step 3: the Premium tier

The router decides which stages a query *needs*. The tier is applied afterwards
in `/ask` (`core/server.py`): with `tier: "premium"` the server turns the
response and review stages on for every query, so Premium always runs the full
pipeline (context, response and review), as the web UI describes. With
`tier: "free"` the router's decision is used as is. All configured providers are free.

### Step 4: fallback (not wired in yet)

`handle_fallback(decision, failed_model, error)` returns an adjusted decision
when a stage fails: a failed review is disabled, a failed context stage leaves
only the response stage, and a failed response stage leaves only the context
stage. It also records the failure in `fallback_history`, readable through
`get_fallback_stats()`.

`server.py` does not currently call `handle_fallback`. In practice, failure
handling today happens inside the pipeline nodes (see the per-stage notes
above), not in the router.

### Example

```text
"hola"                                   → SIMPLE   context model answers alone
"What does a for loop do in Python?"     → MODERATE ("loop" matches once) context + response
"def add(a, b): ... explain this API"    → COMPLEX   context + response
"Explain the Sefer Raziel"               → MYSTICAL  context + response + review
```

## How responses are signed

Signing is handled by `RazielSecurity` (`core/security.py`) and called from the
`/ask` endpoint in `core/server.py`.

| Property | Value |
|---|---|
| Algorithm | RSA, 4096-bit key, public exponent 65537 |
| Padding | PSS with MGF1(SHA-256), maximum salt length |
| Hash | SHA-256 |
| Message | The final response text, UTF-8 encoded |
| Encoding | Signature bytes → Base64 |

### Key lifecycle

On server start (`core/server.py`):

1. `load_keys()` tries to read `keys/private_key.pem` and `keys/public_key.pem`.
2. If either file is missing or unreadable, `generate_keys()` creates a new
   pair and `save_keys()` writes both files as PEM (private key as PKCS8,
   **unencrypted**; public key as SubjectPublicKeyInfo).

The `keys/` folder is git-ignored. **Never commit it.** Because a fresh pair is
created whenever the files are missing, deleting `keys/` changes the server's
identity and older signatures will no longer verify against the new public key.

### Per-request flow

After the pipeline returns, `/ask`:

1. Calls `sign_message(result["response"])`. This signs the **final text after
   the review note was appended**, so the signature covers exactly what the
   user sees. It does not cover `sefer_context`, the timestamp or any other
   field.
2. Immediately calls `verify_signature(response, signature)` as a self-check.
   If it fails, the endpoint answers HTTP 500.
3. Returns the response with the signature in the `signature` field.

`verify_signature` returns `False` on any error, including malformed Base64, so
callers cannot tell a bad signature from a corrupted one.

### What the client receives

The endpoint currently returns `signature[:100] + "..."`: a **truncated**
string kept short for display. A truncated signature cannot be verified. To
verify a response, a client needs the full Base64 signature, which the API does
not expose yet. Keep this in mind if you build tooling on top of it.

### Verifying a signature offline

`scripts/verify_signature.py` verifies signed text reports: it splits a file at
the marker `DIGITAL SIGNATURE (RSA-4096 / SHA-256):`, rebuilds the signature
from the lines after it, and checks it against the text before it using the keys
in `keys/`. It has its own import of `security` that predates the folder
reorganisation (see [CONTRIBUTING.md](../CONTRIBUTING.md#testing)), so run it
with that in mind.

### Limits of the current scheme

- **Integrity, not authorship by a person.** A valid signature proves the text
  was produced by the holder of the private key and has not changed. It says
  nothing about whether the answer is correct.
- **Private key at rest is unencrypted.** The source code notes that
  `BestAvailableEncryption()` should be considered for production.
- **No replay protection.** The timestamp is not part of the signed message.
- The server has no authentication yet, so anyone who can reach `/ask` can
  obtain signed output. See the security note in the [README](../README.md#security-note).

## Provider configuration

Each stage gets its own chat model from `build_stage_model(stage)` in
`adapters/free_llm.py`, using environment variables:

```env
CONTEXT_PROVIDER=groq        # groq | openrouter | gemini | ollama
CONTEXT_MODEL=               # optional override
CONTEXT_TEMPERATURE=0.7      # optional override (0.0 to 2.0)
RESPONSE_PROVIDER=groq
RESPONSE_TEMPERATURE=0.3     # optional override (0.0 to 2.0)
REVIEW_PROVIDER=groq
REVIEW_TEMPERATURE=0.5       # optional override (0.0 to 2.0)
```

Invalid or out-of-range temperature values log a warning and fall back to the
stage default.

All providers are reached through one `langchain_openai.ChatOpenAI` client with
a different `base_url`, so no vendor SDK is needed. If the provider is unknown
or its API key is missing, `build_stage_model` returns a `StageModel` with
`llm=None` and an `error` message instead of raising. That is why the pipeline
can degrade stage by stage. `GET /status` reports each stage's model and
availability.

## Other modules

These sit next to the pipeline but are not part of the `/ask` flow described
above: `core/verification.py`,
`core/wisdom.py`, and `research/wisdom_research.py` (optional ArXiv / Scholar
search with FAISS memory).

## Request lifecycle at a glance

1. `POST /ask` with `message` and `tier` (`free` or `premium`; anything else is
   rejected with HTTP 400).
2. `route_query()` classifies the message and picks the stages.
3. `RazielLogic.process()` runs the graph: context → response → review → check.
4. The final text is signed and the signature is self-verified.
5. The server returns `response`, `sefer_context`, `mandate_check`,
   `timestamp`, a truncated `signature`, `tier_used` and `status`.
