# CodeRAG Graph Coverage（W2）

> 日期：2026-11-16  
> 结论：内部 import 覆盖 99.4%+；525/2,249 不是真实缺口  
> 外部依赖 import 不应算内部图缺失

---

## 1. 为什么旧数字低

旧报告：

```text
imports 2,249
resolved 525
```

未解析的绝大多数是：

```text
import numpy as np
import pytest
from typing import TYPE_CHECKING
import os
from pathlib import Path
```

这些是**外部依赖**，本来就不该映射到本地 code unit。

## 2. 内部覆盖

| 库 | resolved | internal unresolved | external | internal coverage |
|---|---|---|---|---|
| scanpy | 525 | 0 | 1,724 | 100% |
| anndata | 476 | 1 | 1,126 | 99.79% |
| squidpy | 334 | 2 | 1,054 | 99.40% |
| scvi-tools | 1,056 | 0 | 2,024 | 100% |
| snakemake | 483 | 1 | 1,093 | 99.79% |
| ggplot2 | 0 | 0 | 31 | n/a（全外部） |
| dplyr | 1 | 0 | 9 | 100% |
| nf-core/rnaseq | 143 | 0 | 0 | 100% |
| nf-core/scrnaseq | 49 | 0 | 0 | 100% |
| nf-core/atacseq | 80 | 0 | 0 | 100% |

## 3. 剩余 4 条内部未解析

```text
anndata: from .views import ...
squidpy: from squidpy import ...
squidpy: from squidpy.gr import ...
snakemake: from snakemake.report... import ...
```

量级：

```text
4 / 3,140 internal imports
99.87%
```

不再为这 4 条改 parser；记录为已知例外。

## 4. 结论

```text
W2 完成：
  内部 import coverage 99.4%+
  外部依赖单独分类
  图覆盖报告可重复
```

## 5. 复现

```text
python -m code_rag.resolve --library-id <id>
python scripts/code_graph_coverage.py --library-id <id> --output ...
```

`resolve` 必须在 ingest 之后运行；否则 imports 仍是 unresolved。

## 6. 文件

```text
scripts/code_graph_coverage.py
eval/code_rag_stack/graph_coverage.json
```
