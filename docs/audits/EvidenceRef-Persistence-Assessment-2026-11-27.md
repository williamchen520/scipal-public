# EvidenceRef Persistence Assessment（M3b 预研）

日期：2026-11-27
范围：claim evidence 与 proposal evidence 两套持久化
结论：**暂不统一存储；M3a 适配器继续使用**

## 1. 存量

| Store | 行数 |
|---|---:|
| claims.claim_card_evidence | 18 |
| lib_ws_default.proposal_evidence | 0 |
| public.claim_card_evidence（legacy） | 18 |

proposal_evidence 当前无数据。

## 2. 模型差异

```text
claim_card_evidence
  evidence_id, claim_id, paper_id, node_type, node_id,
  relation, strength, quote, rationale, source_type, created_at
  + corpus_snapshot_id

proposal_evidence
  evidence_id, proposal_id, root_node_id, source_kind,
  document_id, document_version, section_path, anchor,
  source_marker, tree_json, tree_hash
```

结论：

```text
claim evidence 偏“行 + quote”
proposal evidence 偏“树 + anchor”
两者语义可共享 EvidenceRef，但存储形态不同
```

## 3. 建议

```text
M3b1 继续用 EvidenceRef 适配器读（当前）
M3b2 新 proposal evidence 写入时同时记录 canonical ref
M3b3 评估 claim evidence 增加 canonical ref 列
M3b4 再决定是否统一表
```

不立即迁移的原因：

```text
proposal_evidence 为空，迁移没有收益
claim evidence 有 legacy public 镜像，需先确认读路径
统一表会影响 tree_hash / 现有 proposal 审计
```

## 4. 验收门槛

```text
新 proposal evidence 100% 有 canonical ref
EvidenceRef round-trip 不变
publication signoff / proposal submit 测试通过
历史 tree_hash 不改
```

## 5. 产物

```text
scripts/evidence_ref_assess.py
docs/audits/EvidenceRef-Persistence-Assessment-2026-11-27.md
```
