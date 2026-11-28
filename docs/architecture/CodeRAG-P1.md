# CodeRAG P1：resolver 与跨文件边

> 日期：2026-11-15  
> 状态：P1 部分完成；检索质量仍未过门  
> 结论：import 边 525 条、跨文件边 1388 条；raw call 15.6% 不能直接解释为内部解析失败

---

## 1. 修复

```text
导入类方法：from pkg import Box; Box.run()
相对 import 目标：from .b import helper -> pkg/b.py
import 边解析：file -> file
resolver 统计区分 calls/imports
snapshot 过滤
```

测试：

```text
tests/test_code_rag_resolve.py  6 passed
```

## 2. 边审计（Scanpy 1.12.5）

```text
calls     total 9126   resolved 1425   unresolved 7701
imports   total 2249   resolved  525   unresolved 1724
cross-file edges 1388
```

解释：

```text
7701 unresolved calls 主要是 numpy/tarfile/warnings 等外部库
不是 7701 个内部函数没解析
```

所以不能再把：

```text
resolved / all calls = 15.6%
```

当成“内部调用解析率”。  
更有意义的口径是：

```text
内部 import 边：525
跨文件边：1388
```

## 3. 仍未解决

```text
外部库调用不进入内部图（合理）
repo map 的 PageRank 被 logging/_settings 等工具模块占据
没有按“使用频率/入口可达性”加权
跨文件 held-out 还没有独立 gold
```

## 4. 结论

```text
P1 resolver 有真实增量（import/class method）
但检索质量没有因此过门
不夸大为 file@1 提升
```

## 5. 下一轮

```text
repo map 改用 query-aware / entrypoint-aware 权重
跨文件 held-out 固定 20 条
再评估是否值得做代码感知 reranker
```
