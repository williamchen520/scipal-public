# CodeRAG 版本元数据计划表（E0/E1）

> 日期：2026-11-16  
> 目标：检索/回答显式带版本，不建执行环境  
> 状态：E0/E1 实施中

---

## 1. 计划表

| ID | 工作 | 验收 | 状态 |
|---|---|---|---|
| E0.1 | `code_environments` 表 | migration 可重复 | 完成 |
| E0.2 | 检测 Python/R/NF manifest | 记录 path/manager/hash | 完成 |
| E0.3 | ingest 写环境元数据 | 新 snapshot 有关联 | 完成 |
| E0.4 | `package_version` fallback | ref/commit 可见 | 完成 |
| E1.1 | search/answer 返回版本字段 | ref/commit/version | 完成 |
| E1.2 | UI 显示版本 | 结果/上下文/回答 | 完成 |
| E1.3 | 测试 | 识别/缺省/不编造 | 完成 |

---

## 2. 表设计

```sql
CREATE TABLE code_rag.code_environments (
  environment_id text PRIMARY KEY,
  library_id text NOT NULL,
  snapshot_id text NOT NULL,
  language text NOT NULL DEFAULT '',
  manager text NOT NULL DEFAULT '',
  manifest_path text NOT NULL DEFAULT '',
  manifest_hash text NOT NULL DEFAULT '',
  project_name text NOT NULL DEFAULT '',
  base_version text NOT NULL DEFAULT '',
  runtime_image text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);
```

---

## 3. 检测规则

### Python

```text
pyproject.toml -> manager=pyproject
requirements*.txt -> manager=pip
environment.yml -> manager=conda
```

### R

```text
DESCRIPTION -> manager=renv
renv.lock -> manager=renv
```

### Nextflow

```text
nextflow.config -> manager=nextflow
```

缺省：

```text
manager=unknown
base_version=ref 或空
```

不编造版本。

---

## 4. API 字段

search hit / context / answer citation：

```text
ref
commit_sha
package_version
environment_id
environment_manager
```

---

## 5. 验收

```text
[ ] 新 ingest 写 environments
[ ] 旧 snapshot 显示 ref/unknown
[ ] search hit 有 version
[ ] answer citation 有 version
[ ] 无 manifest 不伪造
[ ] 1313+ tests OK
```

---

## 6. 不做

```text
不装 Python/R 依赖
不跑测试
不建运行镜像
```

这些是 L7，等 L6。

## 7. 实施结果

```text
code_rag/code_environments
environments.detect/record
ingest 写环境 + package_version
API/UI/answer 版本字段
临时 repo: 0.1.0 / demo-env
```

发现并修复：

```text
pyproject BOM -> 解析失败
upsert 不更新 project_name
reader/owner 新表授权
```

未做：执行沙箱。
