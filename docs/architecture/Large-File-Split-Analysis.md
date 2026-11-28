# 大文件拆分分析（P3）

> 日期：2026-11-16  
> 方法：AST import 反向依赖 + 路由清单 + 函数结构  
> 结论：先拆 `routes/papers_actions.py`，暂不动另外两个

---

## 1. 三个候选

| 文件 | 行数 | 结构 | 受影响模块 | 测试 | 路由 |
|---|---:|---|---:|---:|---:|
| `services/review/review_generator.py` | 2,513 | 1 class / 6 top funcs，最大 func 448 行 | 29 | 13 | 11 |
| `routes/papers_actions.py` | 1,282 | 1 factory，45 route decorators | 18 | 8 | 45 |
| `build_db/build_database.py` | 1,336 | 13 funcs，最大 func 708 行 | 2 | 0 | 0 |

---

## 2. 决策

### 先拆 `routes/papers_actions.py`

理由：

```text
纯 HTTP 组装，不承载核心算法
45 个路由天然按资源分组
export_routes --check 可证明 URL/方法不变
已有 8 个相关测试
```

拆分方式：

```text
routes/papers/
  reviews.py
  annotations.py
  external_ids.py
  enrich.py
  publish.py
  ...
```

保留：

```text
build_papers_actions_blueprint()
  -> 只做 register_* 组合
```

验收：

```text
route+method 仍为 45
URL 不变
测试通过
```

### 暂不拆 `review_generator.py`

```text
29 个依赖模块
13 个测试
核心算法（search/assign）
```

先补 characterization tests，再按 `_get_fulltext_doi_map` / `assign_papers` / `search_and_assign` 分层。

### 暂不拆 `build_database.py`

```text
0 测试
708 行主函数
依赖面小但无安全网
```

先加导入/解析/落库的回归测试，再拆。

---

## 3. P3 执行顺序

```text
P3.1 papers_actions 路由分组
P3.2 review_generator 特性测试
P3.3 build_database 回归测试
P3.4 再拆算法/入库
```

原则：

```text
一次只拆一个文件
先锁行为，再移动代码
不改变 URL/方法/返回
```

---

## 4. 当前状态

```text
分析完成
代码未拆
下一步 P3.1
```

## 5. P3.1 进展

```text
已完成：review/annotations/enrich 等 10 条
文件：routes/papers_actions.py 1282 -> 1141 行
新文件：routes/papers_actions_review.py 156 行
路由：仍 298
测试：1334 OK
```

## 6. P3.1 第二刀

```text
routes/papers_actions_reader.py 241 行
迁出 21 条 reader/native/analysis 路由
papers_actions.py 1141 -> 927
路由仍 298
测试 1334 OK
```

## 7. P3.1 完成

```text
papers_actions.py 927 -> 107
review 156 / reader 241 / local 844
45/45 路由迁出
298 路由不变
1334 tests OK
```

local 仍大，下一刀按 parse vs PDF/supplementary 再拆。

## 8. P3.1b parse 段

```text
parse/list 313 行迁出
local 844 -> 507
context 独立
路由仍 298
测试 1334 OK
```

## 9. P3.1b 完成

```text
local.py 507 -> 21（组合）
pdf 37 / supp 264 / annotations 89 / trace 125
45/45 路由，298 不变
1334 tests OK
```

papers_actions 拆分完成；下一阶段 P3.2 不拆代码，先补 review_generator 特性测试。

## 10. review_generator 拆分

```text
2513 -> 1343
paper_assignment 626
citation mixin 139
render mixin 456
```

旧 import 保持：
`review_generator.assign_papers_to_outline/search_and_assign_papers`

1350 tests OK。

## 11. review_generator draft 拆分

```text
review_generator 1343 -> 730
review_draft 501
review_prompts 149
1350 tests OK
```
