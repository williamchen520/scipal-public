# Solo Lite 执行手册（新手版）

> 日期：2026-11-17  
> 对象：1 人、软件工程经验 < 1 年、维护 10–20 万行  
> 前提：接受两个妥协——没有独立 review、没有强制 merge queue  
> 目标：你不需要记住 12 万行，只需要每天走完一个闭环

---

## 0. 先记住一句话

```text
你管的不是整个代码库，
你管的是：一个任务 + 一道门禁 + 一次回滚。
```

---

## 1. 先懂 5 个词

```text
worktree   同一仓库的另一个工作目录，不污染 dev
branch     一条独立修改线
gate       自动检查（路由/import/domain/迁移）
PR         把分支合并回 dev 的请求
staging    和生产隔离的预发布环境
```

你不需要先懂架构；先懂“改完怎么证明没坏”。

---

## 2. 一次性设置

### 2.1 确认 Python

```powershell
cd D:\sciPal
.\venv_sciPal_py312\Scripts\python.exe --version
```

### 2.2 确认环境文件

```text
SCIPAL_ENV_FILE 指向你的 .env
```

例如：

```powershell
$env:SCIPAL_ENV_FILE = "G:\sciPal_deploy\deploy\.env"
```

不要提交 `.env`。

### 2.3 跑一次基线

```powershell
cd D:\sciPal
.\scripts\solo.ps1 status

.\scripts\solo.ps1 check -Quick -Local `
  -EnvFile "G:\sciPal_deploy\deploy\.env" `
  -Python ".\venv_sciPal_py312\Scripts\python.exe"
```

期望：

```text
LOCAL_GATE_OK
SOLO_CHECK_OK
```

如果这里失败，先别改代码；先修环境。

---

## 3. 每天的主循环

### 第 1 步：回到 dev，确认干净

```powershell
cd D:\sciPal
git switch dev
git pull
git status --short
```

有未提交改动就先处理，不要在脏 dev 上开新任务。

### 第 2 步：写一句验收

```text
任务：修复 CodeRAG 库列表的 workspace 过滤
验收：A 用户的请求看不到 B 用户的库，且现有测试通过
```

写不出来，说明任务还没定义清楚。

### 第 3 步：创建 worktree

```powershell
.\scripts\solo.ps1 start fix-library-filter
```

然后：

```powershell
cd .worktrees\fix-library-filter
```

### 第 4 步：找代码，不靠记忆

```text
用 CodeRAG 查函数/路由
用 scripts/impact_analysis.py 看影响
用 tests/ 找现有测试
```

命令：

```powershell
python scripts/impact_analysis.py --files routes/code_libraries.py
```

### 第 5 步：做最小修改

```text
先改一个文件
先加一个测试
不要顺手重构
不要改无关格式
```

### 第 6 步：先跑相关测试

```powershell
python -m unittest tests.test_code_libraries_routes -v
```

失败时看最后 20 行 traceback，不要从第一行读。

### 第 7 步：跑快速门禁

```powershell
.\scripts\solo.ps1 check -Quick -Local `
  -EnvFile "G:\sciPal_deploy\deploy\.env" `
  -Python ".\venv_sciPal_py312\Scripts\python.exe"
```

通过后再继续。

### 第 8 步：finish + 全量测试

```powershell
.\scripts\solo.ps1 finish -Local `
  -EnvFile "G:\sciPal_deploy\deploy\.env" `
  -Python ".\venv_sciPal_py312\Scripts\python.exe"
```

它会：

```text
local_gate
full tests
git diff --stat
打印 commit/push/PR 命令
```

### 第 9 步：提交并合并

```powershell
git add -A
git commit -m "fix: filter code libraries by workspace"
git push -u origin HEAD
```

在 GitHub 开 PR 到 `dev`，等门禁，合并。

### 第 10 步：清理

```powershell
cd D:\sciPal
python scripts/worktree.py remove fix-library-filter --branch
```

---

## 4. 自审清单（合并前 2 分钟）

```text
[ ] 我只改了任务需要的文件吗？
[ ] 有没有跨领域 import？
[ ] 失败路径有测试吗？
[ ] 回滚需要做什么？
[ ] 我是否把“没测”说成了“通过”？
```

风险改动（认证/DB/检索/部署）：

```text
隔 1 小时再看一次 diff
或让 verifier agent 专门找反例
```

---

## 5. 任务怎么选

### 适合新手

```text
修一个测试
加一个只读字段
补一个错误处理
修文档/注释
小范围 UI 文案
```

### 需要 worktree

```text
改 2 个以上文件
改路由/契约
改数据库/迁移
改检索/回答
```

### 直接拒绝

```text
“把整个检索重构一下”
“顺便优化架构”
“让所有测试都过”
```

拆成 S/M。

---

## 6. 卡住时怎么办

```text
15 分钟规则：
  15 分钟没有进展 -> 停下来写清楚卡在哪
  不要继续让 AI “再试试”
```

动作：

```text
1. 回滚到干净状态
2. 保留错误信息
3. 缩小到一个测试/一个函数
4. 问具体问题，不问“怎么办”
```

禁止：

```text
为了让测试过而删测试
为了合并而跳过门禁
把异常吞掉
```

---

## 7. 每周/每月

### 每周

```powershell
# 全量测试 + 时长
python scripts/run_tests.py --output artifacts/test-duration.json

# 清理 worktree
python scripts/worktree.py list

# 指标
python scripts/dev_metrics.py --test-duration-file artifacts/test-duration.json
```

### 每月

```powershell
# staging 从零启动一次
.\scripts\staging.ps1 -Action up
.\scripts\staging.ps1 -Action status
.\scripts\staging.ps1 -Action down

# 迁移锁
python scripts/migration_status.py --check
```

没有真实部署时，不要写 rollback 时间；`null` 比假数好。

---

## 8. 发布（有服务器时）

```text
1. local_gate
2. full tests
3. staging up + 登录/关键路径
4. migration_status --check
5. deploy event
6. 写清回滚命令
```

记录：

```powershell
python scripts/deploy_events.py record --env staging --event deploy --version <sha>
```

回滚后：

```powershell
python scripts/deploy_events.py record --env staging --event rollback --version <sha>
```

没有记录 = 指标为 null，不是 0。

---

## 9. 第一周练什么

```text
Day 1: 跑通 solo status/check，读 health report
Day 2: 修一个测试或文档，走完整 PR
Day 3: 用 impact_analysis 看一次跨文件影响
Day 4: 做一次 worktree 创建/删除
Day 5: 跑一次 staging up/status/down
```

目标不是学完软件工程，是学会：

```text
改 -> 测 -> 门禁 -> 合并 -> 回滚
```

---

## 10. 你现在不需要学的

```text
Kubernetes
复杂微服务
完整形式化验证
100% 覆盖率
多 agent 调度
```

需要时再学；先保住闭环。

---

## 11. 命令速查

```powershell
# 状态
.\scripts\solo.ps1 status

# 新建任务
.\scripts\solo.ps1 start <task>

# 快速门禁
.\scripts\solo.ps1 check -Quick -Local `
  -EnvFile "G:\sciPal_deploy\deploy\.env" `
  -Python ".\venv_sciPal_py312\Scripts\python.exe"

# 全量 + 自审
.\scripts\solo.ps1 finish -Local `
  -EnvFile "G:\sciPal_deploy\deploy\.env" `
  -Python ".\venv_sciPal_py312\Scripts\python.exe"

# 影响分析
python scripts/impact_analysis.py --files <file>

# 清理 worktree
python scripts/worktree.py remove <task> --branch
```

---

## 12. 一句话

```text
每天只做一个任务，
每个任务都走 worktree -> 测试 -> 门禁 -> 合并，
每次合并都留下可回滚的证据。
```

这就是 Solo Lite 的具体执行。
