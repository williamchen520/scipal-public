# Code Provider Port (C8)

SciPal keeps a single `CodeAuthoringProvider` contract. Providers produce
candidates only; sandbox, rules, compatibility and approval remain owned by
SciPal.

## Providers

```text
local_model    LocalCodeAuthoringProvider (CodeRAG/search + completion)
dsh_acp        DshAcpCodeAuthoringProvider (optional DSH provider)
tool_gateway   ToolCodeAuthoringProvider (C2 Code Intelligence evidence)
other model    implement the same analyze/propose/propose_tests/repair methods
```

`ToolCodeAuthoringProvider` builds its context only through
`CodeIntelligence.symbol_search` / `compose_context` and delegates proposal
generation to the existing `LocalCodeAuthoringProvider` machinery.

## Properties

```text
same provider protocol
same CodeProposal / code digest / parameter facts
same sandbox runners (C5)
same BioCodeRules (C6)
same Compatibility Gate (C4)
same audit and human approval chain
provider never writes production files
```

Model selection is configuration, not a rewrite of the workbench.
