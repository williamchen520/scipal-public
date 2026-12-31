# SciPal executable contract (pilot)

Static contract only. It does not import the Flask app and does not modify
`ARCHITECTURE.json`.

```bash
python scripts/spec_compile.py --write
python scripts/spec_check.py --check
python -m unittest tests.test_spec_contract
```

The runtime app check is intentionally deferred: importing `api_server` needs
the deployment DSN environment.
## 三份契约各管什么

| 文件 | 管什么 | 不做什么 |
|---|---|---|
| `contract/spec.json` | 结构规则、批准链、可执行契约入口 | 不定义业务不变量 |
| `ARCH_CONTRACT.json` | 边界规则（分层、依赖方向、only_new） | 不定义 HITL 状态机 |
| `contract/hitl.spec.json` | I1–I11 业务不变量、HITL 状态与迁移 | 不替代运行时测试 |
| `contract/capabilities/*.json` | 能力契约：身份/入口/资源/action、条款、拒绝语义、实现与测试绑定 | 不替代 `spec.json` 的结构规则与 SDD/HITL 契约 |

- `spec.json` 是 CI 入口，`scripts/check_spec_trace.py` 读取它。
- `ARCH_CONTRACT.json` 是静态边界清单，`tests/test_architecture_contract.py` 消费。
- `hitl.spec.json` 的迁移表必须与 `services/arbitration/transitions.py` 一致。
- `capabilities/*.json` 由 `scripts/check_contract_trace.py` 校验；模板与字段见
  [capabilities/README.md](capabilities/README.md)。
