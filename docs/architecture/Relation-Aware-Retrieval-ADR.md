# 关系感知检索 ADR

> 日期：2026-11-17  
> 状态：FROZEN（2026-11-17）
> 冻结原因：单机语料规模不支持 seed-based 图评测  
> 替代：不采用 SciNet 的“引用情感准确率”口径

---

## 1. 决定

```text
不做 citation sentiment accuracy
做 relation-aware retrieval / link prediction
```

原因：

```text
情感三分类主观、易被多数类吃掉
SciNet 公开脚本的 positive accuracy 混用了结构引用和 LLM 判断
```

---

## 2. 任务定义

给定 seed paper，返回与它存在某种关系的论文：

```text
out_citation            它引用了谁
in_citation             谁引用了它
co_citation             谁和它被同一篇论文共同引用
bibliographic_coupling  谁和它共享参考文献
co_mention              谁和它出现在同一引用上下文（后续）
lineage                 有向、按时间的引用路径（后续）
```

输出：

```text
paper_id
score
per-channel evidence
```

---

## 3. 排序算法

候选生成：

```text
seed 的 1-hop 出边 / 入边
共被引：seed 的 citer 还引用了谁
文献耦合：seed 的 reference 还被谁引用
```

融合：

```text
Reciprocal Rank Fusion
score = sum(1 / (k + rank_channel))
k = 60
```

为什么不用手调权重：

```text
没有标注数据时，权重是拍脑袋
RRF 只依赖各通道内部排序
```

后续可接语义通道：

```text
semantic / BM25 / vector
与图通道做 RRF
```

---

## 4. 评测

### 4.1 链接预测

```text
从 citing paper 的 reference list 隐藏一条边
用其余边构造候选
看被隐藏的 cited paper 是否进 top-k
```

指标：

```text
Recall@k
MRR
nDCG@k
```

切分：

```text
按 citing paper 切分
不按边随机切
```

### 4.2 共被引 / 耦合

```text
隐藏一个共被引或耦合候选
评 top-k 命中
```

### 4.3 谱系

```text
只评有向、时间递增的路径
不随机打乱顺序
不把“任意连通”当正确
```

指标：

```text
Path Exact Match
Ordered Edge Accuracy
```

---

## 5. 不做什么

```text
不评估 citation sentiment accuracy
不把 LLM 当 gold
不把 novelty/disruption 当科学价值
不把任意连通当谱系正确
```

---

## 6. 当前实现

```text
scripts/relation_retrieval.py
  build_channels / channels_from_adjacency
  rrf
  rank_related / rank_from_adjacency

scripts/build_relation_edges.py
scripts/eval_relation_retrieval.py
```

真实图扩展有上限：

```text
max_expand=200
避免高被引论文的 co-citation 展开爆炸
```

测试：

```text
tests/test_relation_retrieval.py
```

下一步：

```text
从 scipal_rebuild 导出真实 citation edges
跑 held-out link prediction
再决定是否加语义通道
```

## 7. 隔离规则

```text
只允许在 scripts/ 和 tests/ 出现
不得进入 routes / services / code_rag / plugins / schema
不得注册 API
不得改 core 数据模型
```

门禁：

```text
tests/test_relation_boundary.py
```

升级路径只能是：

```text
scripts 实验
-> 独立 satellite / 可选插件
-> 有真实指标 + 人工验收
-> 才讨论是否进入主链路
```

## 8. 真实链接预测结果（2026-11-17）

数据：

```text
citations=392,982
edges=338,581
```

评测：

```text
papers=20
negatives/query=50
held-out = citing paper 的最后一条 reference
通道扩展上限 max_expand=200
```

结果：

```text
Recall@10 = 0.0000
MRR       = 0.0246
```

随机基线大约：

```text
1 / (observed + held + negatives) ≈ 0.01–0.02
```

结论：

```text
v0 在 held-out citation link prediction 上接近随机
没有证据表明关系通道能恢复被隐藏的引用
不接主链路
```

原因（待验证）：

```text
held-out 边被移除后，图通道没有信号
外部 DOI 节点没有语义/元数据
co-citation/bibliographic coupling 对“最后一篇引用”不敏感
候选集含大量零分节点
```

下一步只能三选一：

```text
1. 加语义通道（但这就不是纯图算法）
2. 改任务为 closed-world 关系候选（co-citation / coupling）
3. 改任务为 lineage，不再做任意 citation link prediction
```

在任何一项有正结果前，保持 scripts-only。

## 9. 作为基座搜索的微调参数（实验）

不替换基座排序，只做有界先验：

```text
final = base_norm + min(
    max_boost,
    lambda * coverage * recency * stratum * relation_norm
)
```

门控：

```text
coverage  = min(1, citation_count / min_citations)
recency   = 0 if age_days < min_age_days else 1
stratum   = 领域/子领域密度权重，默认 1
max_boost = 0.10，防止关系信号反客为主
```

默认：

```text
lambda = 0.05
min_citations = 3
min_age_days = 180
```

为什么不是全局 lambda：

```text
新论文引用少 -> coverage/recency 直接归零
领域集中 -> stratum 降低
领域分散 -> 关系信号更稀疏，不能给高权重
```

评测：

```text
base retrieval gold
lambda grid
按 age bucket / field density 分层
看 nDCG@10 / Recall@10 是否真的提升
```

代码：

```text
scripts/relation_prior.py
tests/test_relation_prior.py
```

边界：

```text
仍在 scripts/
不接 core 搜索
不注册 API
不改 schema
```

没有真实分层评测结果前，lambda 只能叫“实验参数”，不能叫“已验证参数”。

## 10. 为什么暂时不能跑 λ 网格

先说任务错配：

```text
eval/gold/seed_100.jsonl
  问题 -> 证据句
```

关系先验需要：

```text
seed paper -> 相关论文
```

两者不是同一个任务，直接套 nDCG 是错的。

再说数据：

```text
citations                 392,982
citations_with_doi        326,335
papers                     13,262
exact DOI join                  63
exact title join                80
prefix DOI hits                175
DOI length < 25             71,308
```

结论：

```text
本地引用图太稀疏，且 DOI 大量截断
seed-based evaluation set 建不起来
```

先修：

```text
1. citation DOI 抽取/截断
2. citation -> local paper 映射
3. 20–50 篇人工关系集
```

在此之前：

```text
lambda 只保留实验默认值
不跑“λ 提升 nDCG”的结论
不接基座搜索
```

这不是算法失败，是**评测数据还不成立**。

## 11. DOI 修复结果（2026-11-17）

dry-run：

```text
scanned=392,982
would_update=32,101
```

apply：

```text
updated=32,101
```

审计前后：

```text
                 before   after
exact DOI join       63      62
prefix DOI hits     175   2,898
```

解释：

```text
修复了截断 DOI
但本地只有 13,262 篇论文
大部分引用指向外部文献
本地图仍然稀疏
```

所以：

```text
可以继续用外部节点做图实验
但仍不能建足够的 seed-based 本地评测集
λ 网格仍不跑
```

残余：

```text
doi like '%(%'        9,144
unbalanced            3,541
```

这些 citation 的 raw_text 本身也缺右括号，无法从现有文本修复；需要重新抓取/解析原始 PDF。

所以当前 repair 只能修“raw_text 完整但 DOI 被旧解析器截断”的部分。

## 12. JATS 正则修复与抽样重解析（2026-11-17）

根因：

```text
build_db/jats_parser.py DOI_RE 排除了 ")"
build_db/parsers/grobid_parser.py 同样排除 ")"
```

修复：

```text
DOI_RE 不再排除 ")"
新增括号 DOI 测试
```

抽样：

```text
papers scanned 100
DOI updates 7,019
```

审计：

```text
exact DOI join 62
prefix DOI hits 2,804
```

结论：

```text
解析器根因已修
但本地 13k 论文覆盖仍不足
全量重解析不会自动产生 seed-based 评测集
```

所以仍然：

```text
λ 不跑
关系先验不接基座
```

## 13. 全量重解析结论（2026-11-17）

```text
affected papers        3,488
scanned with XML       1,549
missing XML            1,939
misaligned            73,391 (including per-ref title mismatches)
DOI updates           16,301
exact DOI join            63
prefix DOI hits        2,324
```

结论：

```text
解析器修好了
DOI 也修了
本地图仍然不够
```

原因不是解析，是语料覆盖：

```text
本地 papers      13,262
citations       392,982
大部分引用指向外部文献
```

决策：

```text
停止重解析
不跑 seed-based λ 网格
关系先验保持 scripts-only
除非扩充本地语料/接受外部节点图
```

## 14. 冻结决定

```text
关系图谱方案冻结
保留 scripts/ 作为实验记录
不接基座搜索
不注册 API
不改 schema
```

四个结构性原因：

```text
1. 5 个大领域混杂，引用边稀疏，跨域连通分量碎片化
2. 没有亿级库的冗余样本做火力覆盖
3. 引用图是慢信号，新文献/领域隔离下天然稀薄
4. 补全引文只能把图拼完整，解决不了信噪比先天不足
```

引用解析 bug 不属于冻结范围：

```text
JATS/GROBID 括号截断已修
统一到 build_db/doi.py
持续回归测试
```
