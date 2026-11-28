# Imports UI E2E Checklist

> Manual checklist. Playwright/jsdom are not installed in this environment;
> do not claim automated browser E2E until a runner is added.

## Setup

```text
1. Start SciPal API
2. Open /imports.html in a browser
3. Use a test library: lib_papers
```

## Upload

```text
[ ] choose a PDF/HTML/XML/MD file
[ ] wrong extension is rejected before upload
[ ] >50MB file is rejected
[ ] >50 files is rejected
[ ] library_id with illegal chars is rejected
```

## Timeline

```text
[ ] upload creates import_id
[ ] item shows status / stage / error_code
[ ] queued/running/review polls automatically
[ ] interval grows: 3s -> 6s -> 12s -> 24s -> 30s
[ ] final state stops polling
```

## Repair

```text
[ ] needs_review shows “修正元数据”
[ ] invalid year is rejected
[ ] valid DOI/year is PATCHed
[ ] retry works
```

## History

```text
[ ] recent import appears in “最近导入”
[ ] click “打开” reloads that import
[ ] history survives page reload (localStorage)
[ ] max 10 entries
```

## P7

```text
[ ] batch view appears after process
[ ] 404/503 shows “未启用或尚未创建”
```
