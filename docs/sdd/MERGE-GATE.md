# Conditional Merge Gate

> Rule 13. The waiter executes a human approval; it does not replace it.

## Human approval

```text
批准合并；条件：head SHA <sha>，全绿
```

Then add the label:

```text
merge-approved
```

The label is the approval. AI must not add it.

## Waiter

```bash
python scripts/merge_when_green.py   --pr 1141   --approved-sha <sha>   --timeout 3600   --interval 30   --merge
```

Without `--merge`, it only reports readiness.

## Blocking rules

```text
label missing                 -> exit 2
approved SHA mismatch         -> exit 2
head SHA changed              -> exit 2
any red check                 -> exit 2
any pending check             -> keep waiting
mergeable false/unknown       -> keep waiting
timeout                       -> exit 1
```

Only the latest run per check name is considered; a newer success replaces an
older failure for the same SHA. A new commit requires a new approval.

## Check list

The waiter prints JSON lines:

```json
{"pr":1141,"head":"...","mergeable":true,"checks":{"green":true,"pending":[],"red":[]}}
```

Do not merge on a JSON line with `green: false`.


## Live watcher

```bash
python scripts/pr_watch.py --pr 1167 --interval 20 --until-final
```

Optional webhook:

```bash
SCIPAL_PR_WATCH_WEBHOOK=https://... \
python scripts/pr_watch.py --pr 1167 --until-final
```

It is read-only: no comments, no labels, no merge. It prints only state changes.
