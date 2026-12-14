# 多源文献接入计划

> 状态：执行中（Phase 1）
> 目标：在线数据库只做发现，所有证据必须先经过 raw store / adapter / canonical corpus。

## 1. 问题

当前本地语料主要来自 JATS，但未来要接 NCBI PubMed、PMC、Europe PMC、Crossref、期刊 HTML/JSON-LD、PDF。

这些来源的格式不同：

```text
PubMed XML       PubmedArticleSet
PMC              JATS XML
Europe PMC       JSON / JATS
Crossref         JSON
期刊网页          HTML / schema.org JSON-LD
PDF              二进制 + 版面结构
```

如果每个来源直接写 `papers` 表，会造成：

```text
字段缺失
类型映射不一致
重复论文
许可不明
无法复现
```

## 2. 不变量

```text
I1 原始 payload 不丢，按 raw_hash 不可变保存
I2 只有 canonical corpus 能进入检索/综述/QA
I3 一个 work 只对应一个 paper_id
I4 每条证据都能追溯到 source + source_id + raw_hash
I5 type / evidence_level / license 在入库时确定
I6 综述绑定 corpus_snapshot，可复现
```

## 3. 分层

```text
source adapter
  fetch / load raw
       |
       v
raw store
  raw_documents(raw_hash, source, source_id, payload)
       |
       v
parse -> SourceRecord
       |
       v
normalize / dedupe
       |
       v
canonical corpus
  papers / sections / paragraphs / sentences / embeddings
       |
       v
retrieval / review / QA
```

## 4. Canonical SourceRecord

```text
source                 pmc | pubmed | europepmc | crossref | publisher | pdf
source_id              PMCID / PMID / DOI / URL
source_schema          jats | pubmed-xml | crossref-json | schema-org | pdf
title
abstract
authors
journal
year
doi
pmcid
pmid
article_type_raw
article_type           research | review | abstract | ...
license
full_text_level       metadata_only | abstract | full_text
sections
paragraphs
references
retraction
raw_hash
fetched_at
parser_version
```

## 5. 表

### raw_documents

```text
raw_id
source
source_id
content_type
raw_hash
raw_payload
license
retrieved_at
parser_version
schema_version
```

唯一键：

```text
(source, source_id, raw_hash)
```

### paper_sources（复用现有表）

数据库里已有 `paper_sources`（13,222 行），字段为：

```text
source_id
paper_id
source_kind
source_uri
content_hash
parser
parser_version
is_primary
retrieved_at
metadata
```

主键：

```text
source_id
```

唯一约束：

```text
(paper_id, source_kind, source_uri)
```

因此 Phase 1 **不重建这张表**，只复用它的 provenance 语义。

## 6. Adapter 契约

```python
class SourceAdapter(Protocol):
    source: str
    schema: str

    def fetch(self, query: str) -> list[RawDocument]: ...
    def parse(self, raw: RawDocument) -> SourceRecord: ...
```

要求：

```text
- adapter 不直接写 papers
- adapter 不合并不同来源的分数
- adapter 必须输出 raw_hash / source_id / full_text_level
- 同一 schema 的解析器必须有 golden fixture 测试
```

## 7. 去重

```text
DOI 优先
PMCID 次之
PMID 再次
最后 filename / content_hash
```

同一 work 多来源时：

```text
paper_sources 保留全部来源
papers 只保留一行
is_primary 选 full_text 最高、许可最明确、解析质量最好的来源
```

## 8. 类型与证据等级

```text
full_text_level = full_text    可进入综述证据
full_text_level = abstract     降权，不作为唯一证据
full_text_level = metadata_only 不进入综述证据
```

JATS `article-type`、PubMed PublicationType、Crossref type 统一映射到：

```text
research / review / systematic_review / abstract /
editorial / correction / letter / case_report / other
```

## 9. 分阶段

### Phase 1

```text
SourceRecord + RawDocument
SourceAdapter Protocol
raw_documents / paper_sources 迁移
PMC JATS adapter（复用 jats_parser）
golden fixture 测试
```

验收：

```text
样例 JATS -> SourceRecord 字段完整
raw store 幂等
重复 raw_hash 不重复写
```

### Phase 2（已完成）

```text
PubMed XML adapter
Crossref JSON adapter
dedupe / primary source 选择
registry
```

说明：`fetch()` 的在线发现仍留给 Phase 4 watch；Phase 2 完成 parse 与 dedupe。

### Phase 3（已完成）

```text
PublisherHTMLAdapter       schema.org JSON-LD + meta fallback
PDFAdapter                 pymupdf 文本抽取
gate.evaluate              license / retraction / evidence_level
QuarantineStore            source_quarantine
105_source_quarantine.sql
```

规则：

```text
reject:   缺 title / source_id
quarantine: retracted / non-evidence type / metadata_only / license missing / license not OA
accept:   full_text 或 abstract + CC BY / CC0 / public domain
```

### Phase 4（已完成）

```text
PubMed.fetch / Crossref.fetch
services/sources/discovery.py
scripts/discover_sources.py
services/sources/snapshot.py
ReviewOutput.corpus_snapshot
```

说明：

```text
在线发现用 discovery CLI；--store 写 raw + quarantine
综述生成绑定 corpus_snapshot
watch runner 已通过 services/watch/source_bridge.py 接入：
  Crossref 保持 journal/date 过滤
  PubMed 作为 query 补充候选
  按 DOI 去重
```

## 10. 非目标

```text
不把在线摘要直接喂给 LLM
不跨来源合并相关性分数
不绕过许可下载全文
不在 Phase 1 写具体网站爬虫
```

## 11. 风险

```text
schema drift
许可不明
重复 paper
摘要级记录污染
解析器升级导致旧结果不可复现
```

缓解：

```text
raw store + parser_version
golden fixtures
quarantine
snapshot
```

## 12. 回滚

```text
新增表独立于 papers
Phase 1 不改变现有检索路径
如 adapter 失败，不影响本地 corpus
```

## 13. Phase 1 任务

```text
[x] 104_source_ingestion.sql（只新增 raw_documents）
[x] services/sources/records.py
[x] services/sources/base.py
[x] services/sources/raw_store.py
[x] services/sources/pmc_jats.py
[x] tests/test_source_records.py
[x] tests/test_raw_store_integration.py
[x] 文档与计划书
```


## Watch 实跑记录（2026-12-13）

```text
profile: HCC 免疫治疗
run_id: 14
found: 27
selected: 3
imported_full: 0
imported_abstract: 3
skipped: 11
```

候选全部是 case report，且只有摘要级记录。  
说明 watch 链路已闭环，但证据质量仍是下一层问题：需要把 gate 应用到 watch 入库，而不是只标记“仅摘要”。


### Low evidence 过滤

```text
watch abstract -> papers.acquisition = 'abstract'
                -> papers.paper_type 来自候选
review retrieval -> acquisition='abstract' 的论文不进入证据池
```

这保证 watch 仍可监测摘要，但综述不会把它们当全文证据。


### Case report 降权

```text
case_report  -> confidence <= 0.6, LOW
brief_report -> confidence <= 0.8, MEDIUM
abstract     -> confidence <= 0.5, LOW
review / systematic_review -> +0.1
```

不直接排除，保留临床信号，但降低进入主要结论的权重。


### 综述证据元数据（2026-12-13）

`review detail` 现在保留每张证据卡的：

```text
paper_type
confidence
confidence_level
```

实测综述：

```text
types: review 8 / research 5
levels: medium 13
pass_rate: 0.733
```

本轮没有 case_report 入选，说明降权逻辑存在但未被触发。


### 证据不足拒写

```text
SCIPAL_REVIEW_MIN_PASS_RATE=0.27
SCIPAL_REVIEW_MIN_VERIFIED=3
```

校验后不达标时：

```text
不返回正式综述正文
返回 Insufficient Evidence / 证据不足
stats、warnings、corpus_snapshot 保留
```

实测：

```text
tumor lysis syndrome case-report 主题
pass_rate 0.250 -> 拒写
diabetic panvascular disease
pass_rate 0.733 -> 正常生成
```


### 撰写前预检

```text
evidence_cards < 3 -> 拒写
low_evidence_ratio > 0.6 -> 拒写
paper_coverage < 2 -> 拒写
case_like_ratio > 0.5 -> 拒写
```

预检发生在 outline / LLM 撰写之前，避免为明显不足的语料消耗模型调用。
