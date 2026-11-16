# CodeRAG 版本与环境能力审计

> 日期：2026-11-16  
> 问题：codeRAG 写代码时，是否要按版本建 R/Python 环境？  
> 结论：检索/回答需要版本元数据；执行验证需要独立沙箱，不要塞进 code-api

---

## 1. 现有元数据

| 项 | 现状 |
|---|---|
| repo ref / commit | 有 |
| `code_snapshots.package_version` | 字段有，基本为空 |
| Python 依赖清单 | 未采集 |
| R `DESCRIPTION` / `renv.lock` | 未采集 |
| Nextflow 容器/conda | 未采集 |
| 运行时镜像 | 无 |
| 版本过滤 | 无 |
| 执行沙箱 | 无 |

示例：

```text
scanpy ref 1.12.5
rnaseq ref 3.28.0
package_version 空
```

所以现在能回答“哪个 commit 的代码”，  
不能可靠回答“这个 API 在 1.12 还是 1.13 可用”。

---

## 2. 分两层，不要混

### 第一层：版本感知检索/回答

需要：

```text
library + snapshot/ref/commit
package version
dependency manifest hash
```

用途：

```text
回答里标注版本
搜索结果带 ref/commit
query 可按 version 过滤
避免拿 main 的代码回答固定版本问题
```

成本：

```text
低
```

### 第二层：写代码/执行验证

需要：

```text
Python/R 运行时镜像
依赖锁定
隔离沙箱
测试命令
资源/网络限制
```

用途：

```text
生成代码后实际跑测试
验证 API 在当前版本可用
```

成本：

```text
高
```

结论：

```text
只做检索/回答：第一层足够
要写代码并验证：必须第二层
```

---

## 3. 推荐架构

```text
code_rag.environments
  library_id
  snapshot_id
  language
  manager          pip / uv / conda / renv / nextflow
  manifest_path
  manifest_hash
  runtime_image
  base_version
  created_at
```

API：

```text
GET /libraries/<id>/environment
  返回当前 snapshot 的 env 元数据

search/answer 结果带
  ref / commit
  package_version
  environment_id
```

查询：

```text
version:1.12.5 ...
```

---

## 4. Python 方案

采集：

```text
pyproject.toml
requirements*.txt
environment.yml
setup.cfg / setup.py
```

执行镜像：

```text
python:3.12-slim
+ uv/pip-tools 锁文件
+ pytest
```

不建议：

```text
在 app/code-api 容器里 pip install
每次 query 建环境
```

---

## 5. R 方案

采集：

```text
DESCRIPTION  (Version / Imports / Depends)
renv.lock
```

执行镜像：

```text
rocker/r-ver:<version>
+ renv::restore()
+ testthat
```

注意：

```text
R 包版本/系统库差异大
镜像比 Python 重
```

---

## 6. Nextflow 方案

采集：

```text
nextflow.config
modules/*.nf
container 指令
```

执行：

```text
nf-core 容器
或 Apptainer SIF
```

不要：

```text
在宿主直接跑 nextflow
```

---

## 7. 沙箱要求

```text
独立 worker，不在 code-api
rootless
无网络（或白名单）
CPU/内存/时间限制
只读源码
seccomp/AppArmor
日志/审计
```

HPC：

```text
Apptainer/Singularity
本地 scratch
不写共享盘
```

---

## 8. 分阶段计划

| 阶段 | 工作 | 状态 |
|---|---|---|
| E0 | 采集 Python/R/NF manifest + hash | 未开始 |
| E1 | search/answer 带 version/ref | 未开始 |
| E2 | Python 沙箱跑 pytest | 未开始 |
| E3 | R renv 沙箱跑 testthat | 未开始 |
| E4 | Nextflow/容器验证 | 未开始 |
| E5 | 多版本矩阵/对比 | 未开始 |

建议：

```text
先 E0/E1
只有真的生成并执行代码，才做 E2–E4
```

---

## 9. 对当前产品的判断

```text
现在 codeRAG 是“检索 + 上下文 + 回答”
不是“代码执行平台”
```

所以：

```text
现在不必为 10 个库建 10 套 R/Python 环境
但必须补版本元数据
```

如果以后要做：

```text
生成代码 -> 跑测试 -> 引用结果
```

那环境沙箱是必需项，且应独立服务。

---

## 10. 相关

- `CodeRAG-gap-audit.md`
- `CodeRAG-P0-execution-plan.md`
- `code_rag/schema.sql`
- `scripts/code_onboard.py`
