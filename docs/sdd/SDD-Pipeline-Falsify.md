# SDD-Pipeline-Falsify 自检子系统

归属：元治理层（高于业务层，但不替代人工审批）

启动理由：项目已超过 10 万行，治理管线本身成为独立复杂系统，存在规则漂移、环境分叉、测试污染和原子性破坏风险。

## 触发

```text
1. 任何门禁/预检/仲裁规则变更的 PR
2. 每次 push 到 dev/master/main（严格小于每 20 次提交的最大间隔）
3. 每日本地/CI 定时
4. workflow_dispatch 手动
```

## 四项爆破

### 1. 阈值边界

```text
299 -> NORMAL rc=0
300 -> WARN   rc=0
499 -> WARN   rc=0
500 -> BLOCK  rc=1
存量+测试单文件 200 -> HIGH
```

### 2. 环境一致性

同一 fixture 在 `SCIPAL_ENV=local/ci/dsh` 下运行门禁，规范化输出哈希必须一致。

### 3. 原子回滚

在临时 git 仓库中执行破坏性变异，再恢复，`status` 与文件哈希必须 100% 复原。真实工作区不被破坏。

### 4. 守卫语义

```text
normal -> rc=0
hit    -> rc=1
error  -> rc=2
```

rc=2 是内部错误，不能伪装成 hit。

## 失败优先级

```text
SDD falsify FAILED
=> 禁止合并任何业务代码
=> 治理可信性优先于业务功能
```

不允许跳过、延后、用业务优先掩盖管线腐化，也不允许为了适配业务悄悄放宽门禁。

## 输出

每次生成：

```text
reports/sdd-falsify-latest.md
reports/sdd-falsify-latest.json
```

必须包含：规则一致性、环境一致性、原子性、语义正确性、腐化风险点。

## 执行

```powershell
python scripts/sdd_falsify.py
```

CI job：

```text
sdd-pipeline-falsify
```

该 job 应作为分支保护的必需检查。
