# Agent Plugin Contract

> 版本：1.0
> 日期：2026-11-29
> 状态：normative；面向外部 Agent 插件
> 实现：`services/agents/contracts.py`、`services/agents/intake.py`、`agent_plugins/_sdk/`
> 机器可读：`contract/hitl.spec.json`

## 1. 目的

让一个最小插件只读本文档就能对接 SciPal，不需要读核心源码。

插件只负责：

```text
执行
产出结构化结果
声明证据和 artifact
```

SciPal 负责：

```text
manifest 校验
result schema 校验
evidence/artifact 引用
audit
arbitration intake
```

## 2. 三种插件形态

```text
analysis   生信 / 统计 / 计算
search     检索 / 召回
transform  转换 / 清洗
render     图表 / 可视化
```

本文档对四类都适用；生信额外遵守 `agent_plugins/_sdk/contracts.py`。

## 3. Manifest

```json
{
  "agent_id": "bio.scanpy_clustering",
  "version": "0.1.0",
  "kind": "analysis",
  "engine_ref": "scanpy==1.10.0",
  "execution_adapter": "local",
  "input_schema": {"type": "object"},
  "output_schema": {"type": "object"},
  "state_schema": {"type": "object"},
  "description": "single-cell clustering",
  "arbitration_policy": {
    "intake": "on_conflict",
    "subject_type": "run",
    "default_stance": "neutral",
    "feedback": "bounded"
  },
  "adjustable_parameters": [
    {
      "name": "resolution",
      "type": "number",
      "target_step": "cluster",
      "default": 0.8,
      "min": 0.2,
      "max": 2.0
    }
  ]
}
```

约束：

```text
agent_id      ^[a-z][a-z0-9_.-]{1,80}$
version       semver
kind          analysis/search/transform/render
adapter       local/nextflow/tes/python
schemas       必须是 JSON object schema
parameters    必须有 name/type/target_step
```

## 4. Result

```json
{
  "result_id": "res_001",
  "run_id": "run_001",
  "agent_id": "bio.scanpy_clustering",
  "agent_version": "0.1.0",
  "manifest_hash": "<64 hex>",
  "subject_ref": {
    "subject_type": "run",
    "subject_id": "run_001"
  },
  "status": "completed",
  "actual": {"clusters": 5, "resolution": 0.8},
  "evidence_refs": [],
  "artifact_refs": [
    {
      "artifact_id": "art_001",
      "sha256": "<64 hex>",
      "media_type": "application/json",
      "role": "output"
    }
  ],
  "metrics": {},
  "trace_ref": "artifact://trace/run_001",
  "error": ""
}
```

规则：

```text
completed 必须有 actual 或 artifact_refs
failed    必须有 error，且不得伪造 actual
cancelled 不进入仲裁
manifest_hash 必须匹配 manifest
```

## 5. 证据锚点

当前支持：

```text
literature: char_start / char_end
code:       file_path / line_start / line_end
```

生信扩展（待 W2.2 单独 migration）：

```text
file:   path + sha256
record: table / row / field
metric: value + threshold + unit
```

禁止：

```text
无锚点 quote
自由文本 evidence
把日志当证据
```

## 6. 失败语义

必须区分：

```text
execution_failure   执行失败：OOM、工具错误、超时、参考缺失
insufficient_evidence  证据不足：结果有效但不足以支持结论
invalid_input       输入不合约
scope_rejected      不属于该插件适配范围
```

`failed` 不得返回 `completed` 的 actual；`insufficient_evidence` 不得自动变成
`accepted`。两类都进入 execution failure / HITL 车道。

## 7. 写入纪律

插件禁止：

```text
直接写 claims / publication / arbitration / harness / public
直接改 claim 状态
直接改 arbitration case/decision
直接写 SQL
```

允许：

```text
通过 SDK / service port 提交 Artifact
通过 intake 提交 ArbitrationCase
通过 feedback router 接收反馈
```

## 8. 最小对接流程

```text
1. 提交 manifest
2. SciPal 校验并注册
3. 收到 AgentInput
4. 执行
5. 返回 AgentResult（Artifact/EvidenceRef）
6. Intake 决定是否进入仲裁
7. Feedback 通过 router 返回插件
```

## 9. 版本兼容

```text
manifest 版本与 result 版本必须一致
新增字段：向后兼容，旧 reader 必须忽略未知字段
删除字段：major 版本
新增 anchor 类型：minor 版本 + 兼容说明
```

## 10. 禁止

```text
插件 import 核心 services
插件自带第二套状态机
插件自己审批
插件返回自由文本让 SciPal 猜
插件用注释/临时分支绕过门禁
```

## 11. 验收

```text
一个假想插件只读本文档能写出 manifest + result
不需要读 services/agents/contracts.py
失败/证据不足/越界三类语义可区分
写入纪律可被静态门禁检查
```
