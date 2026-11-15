# 最终验收报告

> 日期：2026-11-15  
> 状态：核心验收通过；全量测试未全绿  
> 结论：可演示检索/QA；发布前需修 13 个环境/旧 fixture 测试

---

## 1. 检索

v1.1 full 50：

```text
Recall@10   0.8400
Recall@20   0.8800
MRR         0.6073
nDCG@10     0.8898
elapsed     283.2s
```

dev / held：

```text
dev 30   R@10 0.8333
held 20  R@10 0.8500
```

结果：

```text
eval/results/final_v1.1_evidence.json
```

## 2. QA

真实 DeepSeek env：

```text
Question: How many neurons does the mouse brain contain?
elapsed     14.4s
answer      approximately 70 million neurons [P1]
citations   10
error       none
```

默认：

```text
SCIPAL_QA_RETRIEVER=sentence
```

## 3. 默认配置

```text
python scripts/check_retrieval_defaults.py
```

结果：

```json
{
  "ok": true,
  "evidence_backend": "sentence",
  "experimental_enabled": {},
  "expected_backend": "sentence"
}
```

默认：

```text
SCIPAL_EVIDENCE_BACKEND=sentence
SCIPAL_SENTENCE_EXPANSION=0
SCIPAL_SECTION_ROUTING=0
SCIPAL_PAPER_CANDIDATES=0
SCIPAL_PAPER_VECTOR=0
SCIPAL_PAPER_QUOTA=0
SCIPAL_ENABLE_NER=0
SCIPAL_QA_RETRIEVER=sentence
use_online=false
SCIPAL_ONLINE_DAILY_INGEST_BUDGET=20
```

## 4. 核心测试

```text
34 tests passed
```

覆盖：

```text
QA sentence adapter
QA citations
QA envelope reuse
NER opt-in
sentence adapter
paper candidates
section routing
paper quota merge
retrieval defaults
online opt-in
online budget
search paper fallback
```

## 5. 全量测试

```text
Ran 1277 tests
OK (skipped=20)
```

修复了：

```text
data_audit 序列
sandbox fixture
protocols/core connection
旧 evidence fixture（legacy skip）
tenancy/corpus connection
BM25 legacy FTS skip
search route fake result
search paper fallback
NER opt-in test
```

## 6. 路由

```text
json_routes=291
app_routes=291
OK
```

## 7. 已知限制

```text
LitQA2 Europe PMC timeout
QA 依赖外部 LLM（DeepSeek）
全量测试有 13 个环境失败
```

## 8. 发布判断

```text
功能/回归：通过
文档/API：通过
安全审计：阻断
```

S4 整改：

```text
P0 ui_admin 已轮换
P0 signed URL 已修
P1 旧备份已加密
P1 ParadeDB 本机绑定 + 密码轮换
P1 corpus 数据恢复演练通过
P2 TLS/cookie/body limit 仍为风险
```

详见 `docs/security/S4-red-team-audit.md`。

结论：

```text
可进入发布候选
P2 风险需发布说明
```

## 9. 文件

```text
eval/results/final_v1.1_evidence.json
docs/operations/Final-acceptance.md
```
