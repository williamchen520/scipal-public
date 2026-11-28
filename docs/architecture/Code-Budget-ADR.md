# ADR：生产代码预算 150k

> 日期：2026-11-17  
> 状态：生效  
> 适用：Solo Lite，单人维护  
> 工具：`scripts/code_budget.py`

---

## 1. 决定

```text
生产代码 ≤ 150,000 行
警告线    140,000 行
硬门禁    150,000 行
```

测试代码不计入生产预算。

---

## 2. 什么算生产代码

```text
后端下载 / 解析 / 审查 / 建库
services / routes / build_db / code_rag
api_server / contracts / config
mcp_server / plugins / docs_rag / bio_viz
data / database
根目录下载、fetch、import、batch、build_abstracts
frontend（不含 vendor）
```

## 3. 什么不算

```text
tests
eval
scripts（运维/开发工具）
self_check.py
vendor / generated / migrations
venv / site-packages / node_modules
```

---

## 4. 当前基线（2026-11-17）

```text
生产代码 97,841 行
上限     150,000
余量      52,159
```

关键分项：

```text
services       52,709
build_db       16,482
routes          7,163
frontend        4,430
code_rag        3,398
data            3,855
mcp_server      2,243
```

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

插件化不是为了把 97k 压到 150k 以下。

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
core + 启用插件仍受 150k 约束
```

---

## 7. 门禁

```bash
python scripts/code_budget.py
python scripts/code_budget.py --strict
```

`--strict`：

```text
低于 140k -> 0
140k–150k -> 1（警告）
超过 150k -> 1
```

接入：

```text
scripts/local_gate.ps1
.github/workflows/arch-guard.yml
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
