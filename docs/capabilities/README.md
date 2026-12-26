# Capability Manifest

P1：只登记、只校验，不做语义阻断。

## 定位

```text
Manifest  项目里已经有哪些可复用能力
SDD       单项能力应该怎样工作
Falsify   存量实现是否持续符合规格
CI        防止绕过登记和精确重复
```

Manifest 是仓库内的事实源；索引和检索是派生物。

## 字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 稳定能力 ID |
| `name` | 是 | 人类可读名称 |
| `status` | 是 | `draft/active/deprecated/refactor` |
| `summary` | 是 | 业务目标，不是函数名 |
| `sdd` | 是 | SDD 文件/条目；当前 active capability 必须非空且路径可解析 |
| `contract` | 是 | 输入、输出、副作用、不变量 |
| `code.entrypoints` | 是 | 路由或文件 |
| `tests` | 建议 | 测试文件 |
| `falsify` | 建议 | Falsify 规则 |

## Falsify schema

Each falsification entry must point to an executable test case:

```yaml
falsify:
  - test: tests/test_example.py
    case: test_invariant_fails
    expectation: the invariant must reject this input
```

`capability_guard.py` verifies that the test file exists and the named case is
present. A capability without a falsify case gets an advisory warning.

## 校验

```bash
python scripts/capability_guard.py
python scripts/capability_guard.py --json
```

当前为 advisory：

```text
errors -> 非零退出
warnings -> 打印，但不会阻断
```

## P1 边界

```text
不做语义相似阻断
不新增 Python 运行时依赖
不替代 SDD
不替代 Falsify
```

下一步 P2 才增加 DSH 前置检索和复用报告。

## P2：前置检索

```bash
python scripts/capability_search.py --query "reuse an approved viewpoint index" --report reports/reuse-report.json
```

输出：

```text
matches
decision: review | new
human_confirmed: false
```

规则：

```text
检索只给建议，不自动判定复用/新建
有命中 -> review
无命中 -> new
```

## P3：精确契约查重

```bash
python scripts/contract_duplicate_guard.py
```

规则：

```text
active 能力 contract 指纹相同 -> 阻断
semantic 相似 -> 本脚本不处理
```

指纹：

```text
sha256(canonical JSON of contract)
```
