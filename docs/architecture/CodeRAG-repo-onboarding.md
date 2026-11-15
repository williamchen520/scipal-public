# CodeRAG 代码入库策略

> 日期：2026-11-15  
> 第一步：怎么下载、下载多少、下载哪些语言  
> 状态：10 个库已浅克隆；下一步 ingest + 计数

---

## 1. 结论

```text
语言：Python / R / Nextflow
数量：首批 10 个库（8 新 + 2 已有）
方式：git shallow clone + 固定 commit + lock file
许可：BSD/MIT，逐库记录
不做：zip 下载、submodule、LFS 大文件、无 license 的库
```

## 2. 下载方式

```text
git clone --depth 1 --no-recurse-submodules --single-branch
```

固定：

```text
repo_url
ref
HEAD commit
LICENSE
path
```

工具：

```text
code_rag/repos.json          选择清单
code_rag/repos.lock.json     实际 commit/license
scripts/download_code_repos.py
```

为什么不用 zip：

```text
zip 丢失 commit，无法复现索引
```

为什么不用 submodule：

```text
代码边界不可控，secret/license 审计困难
```

## 3. 首批 10 个库

| ID | 语言 | 许可 | 大小 |
|---|---|---|---|
| scanpy | Python | BSD-3 | 已有 |
| anndata | Python | BSD-3 | 7.1 MB |
| squidpy | Python | BSD-3 | 7.5 MB |
| scvi-tools | Python | BSD-3 | 26 MB |
| snakemake | Python | MIT | 31.1 MB |
| ggplot2 | R | MIT | 12.7 MB |
| dplyr | R | MIT | 3.8 MB |
| nf-core/rnaseq | Nextflow | MIT | 已有 |
| nf-core/scrnaseq | Nextflow | MIT | 42.9 MB |
| nf-core/atacseq | Nextflow | MIT | 4.8 MB |

新增合计：

```text
135.9 MB
```

## 4. 为什么是 10 个，不是 50 个

```text
首批用于验证 ingest/评测/成本
不是越多越好
```

当前 10 个库预计：

```text
约 10k–20k units（需 ingest 后确认）
```

50k units 目标：

```text
第二批再加 5–8 个较大的 permissive 库
如 scikit-learn / Biopython / statsmodels
```

条件：

```text
首批 unit 数、索引时间、评测通过后再扩
不一次性拉 50 个
```

## 5. 语言取舍

| 语言 | 做 | 原因 |
|---|---|---|
| Python | 是 | parser/生态/现有库 |
| R | 是 | 生信统计代码 |
| Nextflow | 是 | 生信 pipeline |
| JS/TS | 暂缓 | 当前产品需求低 |
| C/C++/Java/Go/Rust | 暂缓 | 无成熟 parser/需求 |

不是“语言越多越好”，是“parser 覆盖 + 评测集能跟上”。

## 6. 入库门禁

```text
license 可识别
无 submodule
secret scan 通过
generated/vendored 标记
active snapshot
embedding coverage 100%
```

## 7. 下一步

```text
1. 对 8 个新库 ingest，统计 units/files/languages
2. 每库建 20 条 held-out
3. 如果 units < 30k，再开第二批
4. 不先做模型
```

## 8. 文件

```text
code_rag/repos.json
code_rag/repos.lock.json
scripts/download_code_repos.py
```
