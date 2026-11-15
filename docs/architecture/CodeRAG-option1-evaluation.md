# 方案 1 评估：代码领域训练 + 代码感知模型

> 日期：2026-11-15  
> 硬件：RTX 4060 8GB / CUDA 可用  
> 结论：**不建议直接做全量方案 1；先做 2 周受控 pilot，未过 gate 就停**

---

## 1. 方案 1 包含什么

```text
1. 建代码领域训练数据（query -> unit/file，含 hard negatives）
2. 训练/微调代码感知 embedding 或 reranker
3. 新建独立 held-out
4. 部署 + 持续维护
```

不是“再调一次权重”。

## 2. 当前基础

```text
代码库          2 个主库（Scanpy、nf-core/rnaseq）
code_units      2595
查询标签        约 40 条（20 dev + 20 hard）
跨库 file@1     0.75
严格自然语言    0.45
```

判断：

```text
数据量不足以训练，也不足以做可靠验证
```

## 3. 数据要求

| 项目 | 最低 | 建议 | 说明 |
|---|---|---|---|
| 训练 query | 1,000 | 3,000–5,000 | 每条 1 positive + 3–5 hard negatives |
| 开发集 | 200 | 300 | 不参与训练 |
| 独立测试 | 200 | 300 | 只测一次，按库/时间切分 |
| 代码库 | 4 | 6–8 | 至少 2 个 Python + 2 个 Nextflow/R |
| 跨文件样本 | 30% | 40% | 不能全是单符号题 |

来源：

```text
现有 40 条（只能做 seed）
CodeRAG-Bench / RepoBench 公开集（先核对 license）
GitHub issue/PR + 代码 diff（query 来自 issue，label 来自 diff）
docstring/函数签名合成 query（需人工抽检）
```

## 4. 模型路线

### 4.1 先做结构特征 LTR（便宜）

```text
特征：
  exact symbol / normalized symbol
  path token overlap
  test/generated 降权
  graph in-degree / import distance
  candidate rank / score
模型：
  logistic regression / LambdaMART
成本：
  CPU，几小时
```

先验证“结构特征是否还有空间”，再决定是否上神经网络。

### 4.2 再微调 small/base（8GB 可做）

```text
embedding: bge-small/base + contrastive learning
reranker:  bge-reranker-base + query-code pairs
方法:      LoRA / 冻结底层
限制:      8GB 只能 small/base，batch 小
```

代码专用 embedding（如 jina-code 类）要先核对：

```text
license
维度/显存
中英文/代码混合效果
```

## 5. 周期与成本

| 阶段 | 人周 | GPU | 产出 |
|---|---|---|---|
| 数据采集/清洗 | 2–4 | 0 | 1k–3k pairs |
| 人工抽检/负样本 | 1–2 | 0 | 质量报告 |
| 结构特征 LTR | 1 | 0 | 快速 baseline |
| 微调 + 消融 | 1–2 | 2–5 天 | 模型 |
| 独立评测 | 1 | 0.5 天 | 报告 |
| 集成/部署 | 1–2 | 0 | API/缓存 |
| 合计 | **7–12 人周** | 3–6 天 | 可维护版本 |

## 6. 主要风险

```text
数据 license（公开 benchmark / GitHub 代码）
secret/PII 进入训练集
同一 repo 泄漏到 train/test
hard negative 质量差 -> 学错
8GB 显存限制模型规模
推理延迟/显存占用影响主服务
模型/数据版本维护成本
```

## 7. Go / No-Go

### 2 周 pilot（建议先做）

```text
300 条 query / 4 个库 / 结构特征 LTR
不训练大模型
```

通过条件：

```text
file@1 相对 baseline +>=5 点
p95 < 2s
跨库不劣化
```

不通过：

```text
停止方案 1
保留 codeRAG 实验功能
```

### 全量方案 1 条件

```text
pilot 通过
且有明确产品需求（不是“看起来应该更强”）
```

## 8. 结论

```text
方案 1 技术上可行
但当前 40 条标签 + 2 个库不足以支撑
直接做全量是高成本、低把握
```

建议：

```text
先做 2 周 pilot（结构特征 + 300 条）
pilot 过 gate 再谈微调
否则接受 codeRAG 为实验功能
```

## 9. 决策

```text
推荐：暂不进入全量方案 1
建议：批准 2 周受控 pilot
```
