# Refactor: E8 Agent Prompt Injection and Secret Boundary

[OVERWRITE_ALLOW]

## Why

Agent prompts can include external papers, context packs and code evidence.
Without an explicit boundary these can carry prompt-injection instructions or
configured secrets into a provider session/subprocess environment.

## Implementation

```text
services/security/prompt_guard.py
  redact_secrets / contains_secret
  assess_prompt_injection
  wrap_untrusted / guard_external_text

code_rag/implement.py
  redact task and snippets
  wrap evidence snippets as untrusted_data

services/agents/bio_code_contracts.py
  redact prompts and wrap BioContextPack handoff

services/agents/ts_agent.py
  strip secret-like env keys
  redact prompts
  block high-risk injection with prompt_injection_blocked

tests/test_ts_agent_provider.py
```

## Compatibility

```text
normal code prompts and provider behavior are unchanged
secret-like env keys are removed from the external agent env
prompt risk assessment is deterministic and additive
```
