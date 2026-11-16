# CodeRAG 能力总表与执行沙箱冻结

> 日期：2026-11-16  
> 目标：明确“检索/上下文/回答/版本/可执行代码”各层边界  
> 结论：执行沙箱暂缓；只有做到“生成可执行代码”才算 complete

---

## 1. 完备定义

```text
CodeRAG complete
  = 能检索
  + 能给出带证据/版本的上下文
  + 能生成可执行代码
  + 能在隔离环境跑测试
  + 结果可引用/可复现
```

当前：

```text
检索/上下文/回答：有
版本元数据：要补
生成可执行代码：没有
执行沙箱：没有，暂缓
```

---

## 2. 能力总表

| 层 | 能力 | 状态 | 说明 |
|---|---|---|---|
| L0 | 代码检索 | 完成 | BM25/bm25_map/Zoekt |
| L1 | 仓库导航 | 完成 | 库/文件树/符号大纲 |
| L2 | 上下文包 | 完成 | target/imports/neighbors/token |
| L3 | 证据回答 | 完成 | 引用校验/拒答 |
| L4 | 版本元数据 | 完成 | ref/commit/environment/UI |
| L5 | 反馈/回归 | 完成 | gate + bad case |
| L6 | 可执行代码生成 | 未开始 | 这是“完备”的门槛 |
| L7 | 执行沙箱 | **暂缓** | 等 L6 真做再上 |
| L8 | 1M 规模 | 部分 | 文件树 P95 不合格 |

---

## 3. 执行沙箱为什么暂缓

```text
当前产品不生成/执行代码
沙箱是独立安全边界
需要镜像/资源/网络/配额/审计
没有 L6，就没有沙箱的输入
```

启动条件：

```text
1. CodeRAG 能生成 patch/function
2. 有测试命令
3. 需要把执行结果作为证据
4. 有独立 worker/沙箱资源
```

技术方向（先记录，不实现）：

```text
Python: python:3.12 + uv/pip lock + pytest
R: rocker/r-ver + renv + testthat
Nextflow: nf-core container / Apptainer
隔离: rootless / no network / CPU+mem+time / read-only
HPC: Apptainer + local scratch
```

---

## 4. L4 版本元数据

目标：

```text
回答/检索结果显式带
  ref
  commit
  package_version
  environment_id
```

计划表：

```text
docs/architecture/CodeRAG-version-metadata-plan.md
```

---

## 5. L6 可执行代码生成

未开始。需要：

```text
代码生成提示
上下文包
测试选择
补丁格式
diff/apply
引用/来源
```

不做：

```text
直接执行任意用户代码
在 app/code-api 内跑
```

---

## 6. 当前优先顺序

```text
1. E0/E1 版本元数据
2. 真实使用/反馈
3. 再决定 L6 是否启动
4. L6 启动后才做 L7 沙箱
```

---

## 7. 相关

- `CodeRAG-environment-capabilities.md`
- `CodeRAG-version-metadata-plan.md`
- `CodeRAG-P0-execution-plan.md`
- `CodeRAG-multitenancy-freeze.md`
