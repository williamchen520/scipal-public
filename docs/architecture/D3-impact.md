# D3 契约级变更影响

> 日期：2026-11-16  
> 状态：完成  
> 工具：`scripts/impact_analysis.py`

---

## 1. 输出

```text
changed
changed_modules
affected_modules
affected_tests
route_candidates
changed_domains
affected_domains
contract_surfaces
required_tests
```

---

## 2. 契约面

```text
api      ARCHITECTURE.json / generated routes
domain   domains.json
schema   deploy/sql / migrations.lock
auth     services/tenancy / contracts
```

规则：

```text
domains.json 变 -> 全部领域 + 全部领域测试
ARCHITECTURE.json 变 -> api 契约 + 全部领域
tenancy 变 -> auth + platform 及依赖领域
```

---

## 3. 示例

```bash
python scripts/impact_analysis.py --files services/tenancy/pg_service.py
```

输出：

```text
affected_domains=platform,literature,code_rag
contract_surfaces=auth
required_tests=...
```

```bash
python scripts/impact_analysis.py --files docs/architecture/domains.json
```

输出：

```text
affected_domains=6
required_tests=全部领域测试
```

---

## 4. 边界

```text
import graph 是静态近似
route_candidates 按 blueprint 粗匹配
required_tests 是建议，不是强制
```

不替代本地/CI gate。
