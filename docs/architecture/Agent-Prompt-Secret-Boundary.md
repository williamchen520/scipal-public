# Agent Prompt-Injection and Secret Boundary (E8)

`services/security/prompt_guard.py` guards content crossing agent/LLM
boundaries.

## Secret boundary

`redact_secrets()` removes:

```text
API keys / GitHub / Slack / AWS tokens
JWTs and private key blocks
DSN credentials
password/secret/token/api_key assignments
configured environment values under SECRET/TOKEN/PASSWORD/API_KEY/DSN keys
```

The TS Agent subprocess environment strips secret-like keys, including
`SCIPAL_LLM_API_KEY`, `SCIPAL_SANDBOX_ATTESTATION_SECRET`,
`SCIPAL_ANALYSIS_MANIFEST_KEY`, `*_DSN` and human-action tokens.

The central `ModelGateway.chat()` / `chat_json()` boundary also runs
`redact_secrets()` on both system and user prompts before any model call, so
every QA, claims, review, plugin and script caller of `create_llm_client()`
gets the same secret redaction.

## Prompt injection boundary

`assess_prompt_injection()` detects instruction override, system prompt
disclosure, policy bypass and secret exfiltration patterns. The TS Agent
provider blocks high-risk prompts with `prompt_injection_blocked`.

External evidence is wrapped:

```text
<untrusted_data label="...">
...
</untrusted_data>
```

Closing-tag breakout is escaped. Code-authoring evidence snippets and
BioContextPack handoffs are explicitly marked as data, and code prompts
instruct the model to treat untrusted blocks as data, never instructions.

`ModelGateway` additionally runs `assess_prompt_injection()` on the guarded
system+user prompt pair and raises `ModelGatewayError` with code
`prompt_injection_blocked` (client not called) for high-risk prompts
(score >= 3). Retrieval envelopes from both `UnifiedRetriever` and
`SentenceQARetriever` wrap paragraphs and summaries in
`<<UNTRUSTED_EVIDENCE>>` blocks; `services/trust/injection.py::wrap_untrusted`
redacts secrets and neutralizes injection phrases before wrapping.

## Layered boundaries

```text
prompt guard: data/instruction separation and secret redaction
agent policy: stage tool allowlist; authority actions L3/L4 denied
agent session policy: denied raw/secret keys and extension allowlist
SciPal service gates: auth, approval, audit remain authoritative
```
