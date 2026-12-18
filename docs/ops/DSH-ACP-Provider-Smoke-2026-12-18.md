# DSH ACP Provider Smoke — 2026-12-18

> Status: transport verified; model execution blocked by missing API key

## What was run

```text
command:
  cmd.exe /c
  C:\Users\...\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd
  --profile acp

provider:
  DshAcpCodeAuthoringProvider
  CodeRAG search + ACP v1 stdio
  cwd: temp workspace

task:
  create a Python normalize(x) function and return a JSON proposal
```

## Result

```text
initialize:  OK
session/new: OK
session/prompt:
  reached DSH turn execution, then failed at the model layer:

  ACP session/prompt failed: Internal error: turn failed:
  llm-deepseek: no API key for provider route "deepseek-official";
  store DEEPSEEK_API_KEY through the credentials service
  (the web Models page writes it), or export DEEPSEEK_API_KEY
  in the launching environment

CodeProposal: not produced
```

## Boundary

```text
The ACP transport handshake, session creation and prompt delivery are verified
against the installed DSH CLI.

Model execution and real CodeProposal generation were not verified because
the acp profile has no configured DEEPSEEK_API_KEY.

The provider remains optional and opt-in; SciPal runtime does not depend on DSH.
Fake ACP stdio tests still cover initialize/session/prompt/close framing.
```

## Next validation (requires human-provided credentials/config)

```text
configure DEEPSEEK_API_KEY for the acp profile or an approved local model
rerun the same smoke
confirm a real assistant message can be parsed into CodeProposal
then run the full propose -> sandbox -> review -> promotion chain
```
