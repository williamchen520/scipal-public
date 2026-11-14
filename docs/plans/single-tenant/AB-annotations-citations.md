# 方案表：A 标注层 + B 引用网络

> 日期：2026-11-14  
> 状态：规划中  
> 当前阶段：A1  
> 依赖：N3 薄插件层  
> 原则：不改 canonical，不覆盖出版元数据，不混入检索分数

---

## 1. 为什么要做

```text
A 标注层
  人读论文的高亮/批注没有留下来
  证据只能来自系统句子，不能来自人的阅读

B 引用网络
  论文之间没有 references / citations
  不能从一篇论文扩展到领域
  外部元数据只有 DOI/title
```

---

## 2. 阶段表

| 阶段 | 目标 | 状态 | 计划表 | 验收 |
|---|---|---|---|---|
| A | 标注层 | in_progress | `A-annotations.md/.json` | 增删改查 + 目标校验 |
| B | 外部 ID + 引用边 | planned | `B-citations.md/.json` | enrich + refs/cites |
| A0 | `paper_annotations` migration | planned | 同上 | 表/索引 |
| A1 | annotation service | planned | 同上 | 目标归属校验 |
| A2 | annotation API | planned | 同上 | CRUD |
| A3 | tests | planned | 同上 | 非法目标拒绝 |
| B0 | `paper_external_ids` + `paper_citation_edges` | planned | 同上 | 表/索引 |
| B1 | external ID service | planned | 同上 | source 隔离 |
| B2 | citation edge service | planned | 同上 | 双向查询 |
| B3 | OpenAlex/Crossref enrichment | planned | 同上 | 无网络可 mock |
| B4 | API + tests | planned | 同上 | refs/cites |

---

## 3. 执行顺序

```text
A0 -> A1 -> A2 -> A3
B0 -> B1 -> B2 -> B3 -> B4
```

A 和 B 独立；先做 A，因为不动外部网络。

---

## 4. 数据边界

### 允许

```text
新表
新服务
新 API
只读 enrichment
```

### 禁止

```text
写 paragraphs
写 sentences
覆盖 papers.title / doi
改 section_type
把 citation_count 混入 relevance
把 LLM 标签当人工结论
```

---

## 5. 与现有模块的关系

```text
A annotation
  -> 挂在 paragraph / sentence 上
  -> 不参与 build
  -> 可被未来 evidence/claim 引用

B citation
  -> paper_external_ids 做身份
  -> paper_citation_edges 做有向边
  -> 不参与 FTS/vector 分数
  -> 只做导航和证据扩展
```

---

## 6. 总验收

```text
1. annotation CRUD 可用
2. annotation 不写 canonical
3. external IDs 可查询
4. references 可查询
5. citations 可查询
6. 未解析 DOI 保留为 edge
7. 外部 API 失败不破坏本地
8. 测试不依赖网络
```

---

## 7. 不在本方案

```text
前端标注 UI
BibTeX / RIS / CSL 导出（C）
claim-evidence 标签（D）
citation graph 可视化
Semantic Scholar 全量接入
多人协作/权限
```
