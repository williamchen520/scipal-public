# 真实综述人工抽检 2026-12-12

## 样本

- review_id: `rev_0b9de8deec03`
- topic: `diabetic panvascular disease`
- model: DeepSeek `deepseek-chat`
- max_papers: 5；use_llm_verify: true；verify_all: true
- stats: `{"controversial": 0, "pass_rate": 0.5, "rejected": 0, "total_evidence": 4, "total_sentences": 10, "unverified": 5, "verified": 5}`
- references: 4；sentences: 10；evidence_cards: 4

## 引用链抽检

正文 5 段，引用编号与参考文献顺序一致：

| 句子 | 证据 | 论文 | 文献编号 | 结论 |
|---|---|---|---|---|
| sent_sec_00_0 | ev_001 | paper_PMC11242658 | [1] | DPD 定义，支持 |
| sent_sec_00_1 | ev_003 | paper_PMC13655242 | [2] | 血管损伤范围，支持 |
| sent_sec_00_2 | ev_003 | paper_PMC13655242 | [2] | 共病加重，支持 |
| sent_sec_00_3 | ev_004 | paper_PMC13566442 | [3] | 遗传/环境/器官交互，支持 |
| sent_sec_00_8 | ev_002 | paper_PMC13626920 | [4] | 多器官网络转向，支持 |

5 条 verified 句子全部有 evidence card，card 内容非空，paper_id 均在 references 中。

## 发现

### P1 结构化 references.title 错误（真 bug）

`references[]` 的 `title` 字段是 `paper_PMC...`，不是论文标题；`formatted` 字段里的标题正确。

```json
{
  "formatted": "Trandafir, M.-F., Savu, O. I., & Gheorghiu, M. (2024). The Complex Immunological Alterations in Patients with Type 2 Diabetes Mellitus on Hemodialysis. Journal of Clinical Medicine. https://doi.org/10.3390/jcm13133687",
  "paper_id": "paper_PMC11242658",
  "section": "2. General Mechanisms of Endothelial Alterations in Patients with Type 2 Diabetes Mellitus",
  "title": "paper_PMC11242658"
}
```

影响：直接消费 API `references[].title` 的前端/导出会显示 paper_id。

### P2 通过率 50%，内容偏薄

10 句生成，5 句 verified，5 句 unverified 被排除；只生成 1 个章节，4 条 evidence cards。

被排除的 5 句集中在 ev_004/ev_002 卡片覆盖不足，不是模型编造引用，而是证据卡片太窄。

### P3 定义句来源偏移

sent_sec_00_0 引用 paper_PMC11242658（T2DM 血液透析免疫改变），其中确实出现 DPD 定义，但该文主题不是 DPD 综述。引用链成立，主题代表性偏弱。

### P4 排版小问题

正文出现 `diabetes . [1]` 这类空格；`References` 列表正常。

## 结论

引用链完整性通过：正文编号、references、evidence card 能一一对应，未发现伪造引用。

科学完整性不通过：证据卡片少、章节单一、50% 句子被丢弃，当前输出只能作为草稿，不能作为正式综述。

## 建议

1. 修 `references[].title`，并加 E2E 断言 title 不是 `paper_` 开头。
2. 增加 evidence card 数量/章节覆盖，避免 5 句全部挤在同一张卡上。
3. 对被 LLM 判 unverified 的句子做一次人工抽检，判断是检索问题还是提示词问题。
4. 正式发布前保留人工审阅，不把 pass_rate 当科学质量指标。

## 修复后复测（2026-12-13）

```text
review_id: rev_ab52570f24dd
质量分: 72/100（单章 78 -> 双章 72）
sections: 2
evidence cards: 13
references: 9（只保留正文实际引用）
pass_rate: 0.385
verified: 10
unverified: 16
```

章节覆盖从 1 提到 2，但 pass_rate 从 0.50 降到 0.385。  
说明“拆章节”解决了结构问题，但没有解决证据与写作匹配问题；下一步应减少每节证据噪音，而不是继续加卡片。

## 文章类型修复与复测（2026-12-13）

回填前：

```text
J: 13,287  (100%)
```

从 2,820 个 JATS XML 回填后：

```text
J                 10,468 (78.8%)
research           1,659 (12.5%)
review               637 (4.8%)
abstract             127 (1.0%)
brief_report          68
editorial             65
letter                62
case_report           56
systematic_review     40
correction            29
commentary            22
...
```

- 导入层已改为读取 `article-type`，新导入不再全部写成 J。
- 综述检索已排除 editorial / correction / letter / commentary / retraction / obituary / reply。
- 仍有 10,468 篇 J 无法回填，因为本机没有对应 XML；这是残余风险。

复测：

```text
review_id: rev_eda3f6d7d484
sections: 2
cards: 13
references: 10
pass_rate: 0.385 -> 0.438
```

类型过滤让通过率回升，但仍未回到 0.5。

## 全量 XML 回填（2026-12-13）

原始 XML 不在 `D:\sciPal\documents_xml`，完整语料在：

```text
F:\scipal_data\documents_xml   (13,293 个 XML)
```

全量回填后：

```text
abstract            4,988  37.5%
research            4,679  35.2%
review              1,162   8.7%
other                 806   6.1%
editorial             518   3.9%
case_report           279   2.1%
brief_report          203   1.5%
correction            169   1.3%
letter                163   1.2%
J                      84   0.6%
systematic_review      52   0.4%
...
```

只剩 84 篇 J 无法判定。

### abstract 试验

尝试把 abstract 从综述证据池排除：

```text
sections: 2
pass_rate: 0.259
```

比保留 abstract（0.438）更差，说明当前检索/写作瓶颈不只是类型。  
已回退排除策略，abstract 继续保留但置信度降为 0.5。
