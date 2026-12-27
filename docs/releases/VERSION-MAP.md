# 版本轨说明

- `VERSION`：`V33.97`，内部构建号，随每次合并递增。
- 最新发布 tag：`v0.1.5-research-preview`（2026-11-24）。
- `dev` 是集成分支；`main` 只接收经过发布验收的提交，因此会阶段性落后 `dev`。

## 对应关系

| 轨道 | 值 | 用途 |
|---|---|---|
| 内部构建 | `V33.97` | 当前 dev 运行时展示、变更追踪（尚未发布 tag） |
| 发布 tag | `v0.1.5-research-preview` | 对外预览版本 |
| 集成分支 | `dev` | 所有工单合入 |
| 稳定分支 | `main` | 发布验收后快进 |

发布时先更新 `VERSION` 与 `CHANGELOG.md`，再打 tag，最后把 `dev` 合入 `main`。
`main` 落后 `dev` 是预期状态，不是分叉。

历史 tag `v33.96-research-preview` 属于较早的内部构建标签；它与
`v0.1.5-research-preview` 是不同发布轨，不要将两者当作同一版本。
