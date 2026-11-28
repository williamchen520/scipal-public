# Development Process

> Date: 2026-11-28
> Status: v3, current default process
> Sources of truth: `.dsh_rules` > `ARCHITECTURE.json` > `contract/spec.json` > module boundaries > generated artifacts
> Principle: search before writing; contract before code; deterministic gates + human merge

## 1. Iron rules

```text
1. One PR, one topic
2. Search existing implementations first; write a reuse check
3. Contract changes require a plan and human approval
4. Code, tests and docs ship together
5. All CI gates pass
6. Human explicitly says "approved to merge" before merge
```

Forbidden:

```text
AI self-merge
multiple topics in one PR
splitting one change to evade the 500-line gate
changing JSON contracts backwards to make tests pass
Agents writing other contexts' tables
```

## 2. Six phases

### Phase 0 Intent

```text
one sentence: what problem
classify: docs / bug / feature / contract / schema / Agent
```

### Phase 1 Reuse check

```text
search same/nearby functions
search same directory
search synonyms/routes
search capability manifest
if nothing fits, explain why reuse is impossible
```

Output: `0.3 Reuse check` in the PR body.

### Phase 2 Plan

Required for any of:

```text
ARCHITECTURE.json
schema / migration
route / auth / tenancy
AgentManifest / AgentResult / ArbitrationFeedback
Harness schema
```

Plan must state:

```text
what changes
why
impact
rollback
tests
```

Wait for human approval before code.

### Phase 3 Implement

```text
small commits
code + tests + docs
no unrelated refactors
```

### Phase 4 Verify

```bash
python scripts/validate_arch.py
python scripts/spec_compile.py --check
python scripts/migration_status.py --check
python scripts/schema_migration_guard.py
python scripts/contract_duplicate_guard.py
python scripts/capability_guard.py
python scripts/drift_guard.py --base origin/dev --strict
python scripts/reuse_gate.py --base origin/dev
python scripts/capability_binding_guard.py
python -m unittest discover -s tests -p "test_*.py"
```

### Phase 5 PR

Required headings:

```text
## 0. Collaboration self-check
## 1. Background
## 2. Core changes
## 3. Benchmark metrics
```

New core modules require `0.3 Reuse check`.

### Phase 6 Merge

```text
all CI green
human explicitly says "approved to merge"
squash merge
sync Gitee
```

## 3. Architecture changes

Routes / schema:

```text
1. propose JSON change
2. human "approved to modify"
3. edit ARCHITECTURE.json
4. validate_arch.py
5. implement
6. validate_arch.py again
7. refresh generated graph
```

New migration:

```text
1. number + description + rollback
2. backup
3. migration lock
4. schema guard
5. apply locally
6. record in docs/audits or PR
```

## 4. Agent / Harness / Arbitration changes

### New Agent

```text
1. AgentManifest
2. AgentResult schema
3. execution adapter
4. arbitration policy
5. adjustable parameters
6. tests: manifest / result / intake
7. do not modify arbitration core
```

### Arbitration changes

```text
1. change contracts first
2. do not import Agents
3. new behavior goes through adapters / intake
4. update Arbitration-Independence.md
```

### Harness changes

```text
1. do not put a production Agent runtime into Harness
2. do not write claims / arbitration tables
3. new executor goes through ExecutionAdapter
```

## 5. Testing requirements

```text
at least one positive test per feature
at least one rejection test per contract
at least one migration/read test per schema change
at least manifest/result/intake tests per Agent
```

Forbidden:

```text
happy path only
mocking away all DB behavior
bypassing human approval in tests
```

## 6. Commit conventions

```text
feat:
fix:
docs:
test:
chore:
refactor:
```

Large changes:

```text
300+ lines: add [LARGE]
500+ lines: require [BULK_CHANGE_APPROVED] + human review
```

## 7. Rollback

```text
code: git revert
schema: rollback script / backup
arbitration: keep event stream, never delete history
Harness: runs are immutable, mark cancelled
```

## 8. Documentation sync

Must update:

```text
architecture boundary -> docs/架构说明.md
gates -> docs/工程治理门禁规范.md
modules -> docs/开发-模块手册.md
Agent/Harness -> docs/architecture/
```

English mirrors live in `docs/en/`.
