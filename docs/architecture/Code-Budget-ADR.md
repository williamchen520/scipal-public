# ADR：生产代码预算 175k

> 日期：2026-11-17  
> 更新：2026-12-21（前端不计入生产代码；当前基线同步；上限 175k；警告线 150k）
> 状态：生效  
> 适用：Solo Lite，单人维护  
> 工具：`scripts/code_budget.py`

---

## 1. 决定

```text
生产代码 ≤ 175,000 行
警告线    150,000 行
硬门禁    175,000 行
```

测试代码和前端代码不计入生产预算。

---

## 2. 什么算生产代码

```text
后端下载 / 解析 / 审查 / 建库
services / routes / build_db / code_rag
api_server / contracts / config
mcp_server / plugins / docs_rag / bio_viz
data / database
根目录下载、fetch、import、batch、build_abstracts
```

## 3. 什么不算

```text
tests
eval
scripts（运维/开发工具）
self_check.py
frontend / web（前端不计入生产代码）
vendor / generated / migrations
venv / site-packages / node_modules
```

---

## 4. 当前基线（2026-12-21）

```text
生产代码 133,143 行
警告线   150,000，余量 16,857
上限     175,000，余量 41,857
```

关键分项：

```text
services       83,982
build_db       16,614
routes         10,740
code_rag        5,840
data            3,855
mcp_server      2,807
plugins         2,333
```

前端 `frontend/` 与 `web/` 由前端架构治理单独检查，不计入
`production_lines`。

---

## 5. 为什么不是“测试也砍掉”

测试不计入 **LOC 预算**，但仍然是维护成本：

```text
测试 26,936 行
scripts/eval 26,283 行
```

所以：

```text
LOC 预算只约束产品代码增长
不等于测试/工具可以无限膨胀
```

---

## 6. 和插件化的关系

插件化不是为了靠拆分绕过 175k 上限。

插件化是为了：

```text
可选功能可关闭
失败功能可卸载
新功能不污染内核
```

规则：

```text
新功能默认插件
只有 kernel 变更才进 core
插件代码单独统计
core + 启用插件仍受 175k 约束
```

---

## 7. 门禁

```bash
python scripts/code_budget.py
python scripts/code_budget.py --strict
```

`--strict`：

```text
低于 150k -> 0
150k–175k -> 1（警告）
超过 175k -> 1
```

接入：

```text
scripts/local_gate.ps1
.github/workflows/arch-guard.yml
```

### 7.1 150k 预警线行为

达到或超过 150,000 行后：

```text
不新增 core feature
只允许 bug fix / governance / refactor / 可禁用插件
新增 core feature 需要明确豁免、理由和到期日
```

---

## 8. 例外流程

超预算时只能：

```text
1. 删除/合并旧代码
2. 抽成可禁用插件（并减少 kernel）
3. 明确批准临时豁免，记录到期日
```

不能：

```text
改统计口径
把代码挪到 tests/
把代码挪到 scripts/
把代码挪到 vendor/
```

---

## 9. 后果

```text
生产代码增长可见
插件化有明确动机
单人维护有上限
```

代价：

```text
每次新增功能要判断 core/plugin
插件契约有额外成本
```

这是有意接受的成本。
