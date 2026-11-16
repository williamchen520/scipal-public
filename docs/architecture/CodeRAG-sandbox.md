# CodeRAG Sandbox（L7）

> 日期：2026-11-17  
> 状态：CLI runner 完成；未接公开 API  
> 目的：在隔离环境跑生成代码的测试，不执行于 app/code-api

---

## 1. 使用

```bash
python scripts/code_sandbox.py \
  --proposal proposal.json \
  --test-module test_proposal \
  --image scipal-app:latest \
  --timeout 60
```

输出：

```text
status=passed/failed/timeout
exit_code
duration_seconds
stdout/stderr
```

---

## 2. 隔离

```text
--network none
--read-only rootfs
--tmpfs /tmp 64m
--memory 512m
--cpus 0.5
--pids-limit 128
--cap-drop ALL
--security-opt no-new-privileges
--user 65534:65534
-v <temp workspace>:/workspace:ro
```

临时 workspace 每次创建、结束删除。

---

## 3. 边界

```text
不挂载仓库源码
不注入环境变量/密钥
默认无网络
不能写 workspace
不自动 apply
```

---

## 4. 实测

合成 proposal：

```text
src/mathmod.py
test_proposal.py
```

结果：

```text
status=passed
exit_code=0
duration=7.31s
Ran 1 test in 0.001s
```

---

## 5. 限制

```text
需要 Docker
镜像必须包含项目依赖
Docker socket 本身是高权限，只适合本地可信用户
不是公开执行服务
timeout 只杀 docker client + container name
```

---

## 6. 下一步

```text
1. 接 /implement/execute（需要审批 token）
2. 按库选择镜像/依赖
3. 限制并发
4. 记录执行事件
```

在接入 API 前，不能宣称“生成代码可在线验证”。
