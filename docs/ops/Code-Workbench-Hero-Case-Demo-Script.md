# Code Workbench Hero Case 演示稿

> Date: 2026-12-23  
> Audience: 科研团队 / 技术合作方 / 投资或产品评审  
> 目标: 用 2-3 分钟讲清 SciPal 的价值，不把它说成“更聪明的 agent”

## 一条命令跑完三层证据

```powershell
python scripts\run_hero_case_demo.py
```

默认模式回放已记录证据，并现场运行隐藏参数提取。要同时重跑代码
sandbox：

```powershell
python scripts\run_hero_case_demo.py --live
```

输出：

```text
eval/results/hero_case_demo.json

code_bad_failed
code_good_passed
parameter_matches
scanpy_completed
scanpy_shape
scanpy_artifacts
```

## 30 秒版本

> AI 已经能写科研代码，但“看起来合理”不等于“真的能工作”。  
> 我们让一个 local-model agent 给代码加 docstring，它交出的 proposal 结构合法，却悄悄删掉了一个已有函数。  
> SciPal 在 sandbox 里跑了真实测试，马上捕获了失败；修正后再通过。  
> SciPal 的价值不在于让模型更自由，而在于让模型的科研行为有证据、有边界、可追溯、可被人类接受或拒绝。

## 2 分钟版本

### 问题

科研代码工作有一个很危险的失败模式：

```text
agent 的输出看起来合法
但它可能改变已有行为
它可能丢掉一个函数
它可能用错工具版本
它可能改错关键参数
```

普通 agent demo 往往只展示：

```text
“它生成了一个文件”
```

但科研工作需要：

```text
“它生成的代码有没有破坏已有行为？”
```

### 一个真实捕获

```text
任务：
  给 src/mathmod.py 的 add() 加 docstring，不改变行为。

agent proposal：
  def add(a, b):
      """Return the sum of a and b."""
      return a + b
```

这个 proposal 看起来很好，但原来的 `sub()` 函数被整段覆盖掉了。

SciPal 在 Docker sandbox 里运行测试：

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

修正后的 proposal 保留了两个函数：

```text
test_add ... ok
test_sub ... ok
```

### SciPal 的作用

```text
agent 可以提出方案
SciPal 检查 proposal
SciPal 在 sandbox 执行
SciPal 记录测试结果和来源
人类看证据后再决定
```

我们的主张不是“agent 很聪明”，而是：

> **SciPal 是让 agent 的科研行动可以被科学地信任的那一层。**

## 5 分钟版本

### 1. 定位

```text
SciPal 不是 model-first agent framework
SciPal 是 evidence / execution / governance base
```

agent runtime 可以替换：

```text
local model
DSH
Pi / TS Agent
```

但以下内容不能被替换：

```text
case / run
evidence / citation
ToolContract / ToolRelease
sandbox
human gate
audit
```

### 2. 证明

```text
local_model: proposal 3/3, sandbox test 0/3
DSH:         proposal 3/3, sandbox test 2/3
TS Agent:    proposal 3/3, sandbox test 2/3
```

这个小样本最重要的发现不是 provider 排名，而是：

```text
proposal 成功 != 真实代码成功
```

### 3. 差异化

```text
普通 agent:
  让模型做更多

SciPal:
  让模型做过的事情可以被信任
```

具体是：

```text
证据来源
工具版本
参数
sandbox 测试
人类审批
审计追踪
```

### 4. 边界

不能宣称：

```text
AI 自动发现生物学规律
AI 可以替代临床判断
agent 可以自己批准证据
```

可以宣称：

```text
SciPal 捕获了 agent 看似合理但实际失败的代码
SciPal 保留了失败证据
SciPal 把最终决定交还给人
```

### 5. 下一步

```text
继续扩展真实 code workbench case
增加真实工具 / 参数 / 版本
扩展到真实外部验证
桌面发布等待签名证书
```

## 演示步骤

```text
1. 打开 Code Workbench
2. 点击 Hero Case
3. 展示 bad proposal 和 failed test
4. 展示 good proposal 和 passed test
5. 解释：模型输出不是 authority，证据和审批才是
```

本地命令：

```powershell
python scripts\run_code_workbench_hero_case.py
```

## 不要讲的故事

```text
“我们做了一个很自主的科研 agent”
“AI 可以替代科学家判断”
“我们的 agent 一定比别的模型聪明”
```

更准确的故事是：

> **我们把 agent 放进一个可被科学验证的执行框架里。**
