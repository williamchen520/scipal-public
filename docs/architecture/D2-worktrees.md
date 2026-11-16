# D2 一任务一 worktree + merge queue

> 日期：2026-11-16  
> 状态：脚本/workflow 完成；仓库 merge queue 设置待开

---

## 1. 原则

```text
一个任务一个 worktree
一个任务一个分支
禁止两个 agent 改同一文件
合并串行化
```

---

## 2. Worktree

创建：

```powershell
python scripts/worktree.py new parser-fix --base dev
```

结果：

```text
.worktrees/parser-fix
branch task/parser-fix
```

查看/删除：

```powershell
python scripts/worktree.py list
python scripts/worktree.py remove parser-fix --branch
```

规则：

```text
.worktrees/ 不提交
同一任务名不能重复创建
删除默认保留分支，--branch 才删
```

---

## 3. Merge queue

新增：

```text
.github/workflows/merge-queue.yml
on: merge_group
run: scripts/local_gate.ps1
```

启用需要仓库设置：

```text
Settings -> Branches -> dev
Require merge queue
Require status checks: merge-queue / gate
```

未启用时：

```text
workflow 不会触发
普通 PR 仍走 arch-guard/pr
```

---

## 4. 并行约束

```text
parser-fix     -> .worktrees/parser-fix
review-fix     -> .worktrees/review-fix
```

禁止：

```text
两个 worktree 同时改同一文件
一个 worktree 跨多个领域做大重构
```

跨领域任务先拆成多个任务。

---

## 5. 当前限制

```text
GitHub merge queue 未开
没有自动 rebase/冲突解决
没有 agent 身份隔离
```
