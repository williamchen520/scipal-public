# Artifact Output Storage

> 状态：S10 最小实现（manifest + policy）。内容存储仍在各自的 store 中，manifest 只做指针目录。

## 三种模式

| 模式 | 用途 | 持久性 | accepted |
|---|---|---|---|
| `ephemeral` | 草稿、sandbox 中间产物、一次性代码 | TTL / 可丢 | 禁止 |
| `private` | 用户私有结论、未公开代码 | 标准保留 | 允许 |
| `classified` | 默认；按产物类别进独立库 | 永久 | 允许 |

默认：

```text
storage_mode = classified
visibility  = private
state       = draft
```

`ephemeral` 是显式选择，不是默认。
任何 `accepted` 产物都不能是 `ephemeral`，否则证据链会断。

## 按类别分库

```text
claim / assessment
  -> scipal_core

code artifact
  -> scipal_artifacts.artifact_payloads（独立库）
  -> manifest.storage_ref = artifact://<artifact_id>

code search
  -> scipal_code（派生索引）

execution trace
  -> scipal_trace（派生/审计）
```

不跨库合并分数，不做统一联邦索引。
用户检索时必须显式选择 scope。

## manifest 的职责

`artifact_manifest` 在 `scipal_core`，只保存指针和元数据；payload 在 `scipal_artifacts.artifact_payloads`：

```text
artifact_id
artifact_class
storage_mode / retention / state
content_hash / storage_ref
source_claim_ids / source_evidence_ids
owner_id / workspace_id / visibility
environment_hash / test_status / license
```

它不是统一内容库，也不参与全文检索。
它的作用是回答：

```text
这个产物从哪个 claim/evidence 来？
它的 hash、环境、测试状态是什么？
它是草稿、accepted，还是已弃用？
```

## CLI

```powershell
# 草稿，一次性
python scripts/artifact.py create `
  --class code --content "print(1)" `
  --mode ephemeral --storage-ref logs/tmp/demo.py --apply

# 私有、可接受
python scripts/artifact.py create `
  --class code --content-file out.py `
  --mode private --storage-ref artifacts/out.py --apply

# 分类默认，写入独立 payload store
python scripts/artifact.py create `
  --class code --content-file out.py `
  --mode classified --store --apply

python scripts/artifact.py fetch --id art_... --out out.py

python scripts/artifact.py list --owner local
python scripts/artifact.py show --id art_...
python scripts/artifact.py promote --id art_... --mode classified --apply
```

## 规则

```text
1. accepted 不能 ephemeral
2. manifest 只是指针，不是内容仓库
3. 不默认跨库检索
4. private 用 visibility/owner 控制，不按用户建库
5. 代码索引和 trace 始终是派生数据
6. 所有 promote 写 artifact_manifest_events
```

## Read API

```text
GET /api/artifacts
GET /api/artifacts/<artifact_id>
GET /api/artifacts/<artifact_id>/payload
GET /api/artifacts/<artifact_id>/export
POST /api/artifacts/<artifact_id>/promote
POST /api/artifacts/<artifact_id>/scope
```

- list/detail return manifest JSON
- promote is explicit, human-token protected, and requires accepted formal source claims
- promotion freezes `source_claim_hashes`; later claim edits invalidate publication
- payload returns stored bytes with media_type
- create remains CLI; promote is an explicit API/MCP action
- promote never auto-accepts a draft

## MCP

```text
scipal-artifact
  artifact_list
  artifact_get
  artifact_promote
```

Payload download stays on HTTP; binary is not smuggled through MCP text.
