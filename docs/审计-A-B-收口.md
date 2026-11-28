# A+B 收口审计

> 日期：2026-11-14  
> 范围：A 标注层 + B 引用网络  
> 状态：通过（有一个数据稀疏问题）  
> 结论：代码可用；真实引用图目前为空，因为本地库没有 69 篇被引论文

---

## 1. 回归

```text
test_paper_annotations   8 passed
test_paper_citations     4 passed
test_pipeline_adapters   4 passed
test_import_lanes        7 passed
test_import_code_index   3 passed
合计                    23 passed
```

## 2. 路由

```text
json_routes=291
app_routes=291
OK
```

AB/A/B 计划：

```text
AB  done
A   done
B   done
```

## 3. 数据质量

```text
paper_external_ids     2
paper_citation_edges   69
resolved_edges          0
unresolved_edges       69
cross_paper_index       0
```

来源：

```text
openalex 69
duplicate edge_id 0
```

## 4. 为什么 69 条全部 unresolved

`paper_import_8b2d5a83536d` 的 69 篇 references 都不在本地 `papers` 表里。

这不是解析失败：

```text
edge 已写入
dst_doi / dst_external_id 已保留
provenance 已保留
```

只是：

```text
本地没有 dst paper
所以 dst_paper_id=NULL
所以 cross_paper_index 无投影
```

## 5. 图投影读取验证

用现有两篇本地论文构造一条审计边：

```text
src paper_import_8b2d5a83536d
dst paper_import_6fb7a09b1bab

projected True
PGGraphTraverser.get_neighbors(out)
  -> 1 neighbor
  -> paper_import_6fb7a09b1bab / cites
```

说明：

```text
投影链路可用
graph_traverser 能读到
当前空是因为数据没有本地 dst
```

## 6. 发现

### 6.1 citations=0

OpenAlex 对这篇论文返回 0 条 cited_by。  
不是代码错误，但说明：

```text
未来论文可能没有引用数据
需要 UI/报告区分“无数据”和“失败”
```

### 6.2 引用图稀疏

当前只有 2 个 external IDs、69 条 unresolved 边、0 投影。  
这是本地库规模问题，不是 B 的实现问题。

### 6.3 A+B 不改 canonical

A 只写 `paper_annotations`。  
B 只写 `paper_external_ids` / `paper_citation_edges` / `cross_paper_index` 投影。  
没有改 `papers` / `paragraphs` / `sentences`。

## 7. 结论

```text
A+B 代码收口
23 tests passed
291 routes
annotation CRUD 可用
external IDs 可用
references/citations 可用
enrichment 可用
图投影可用
```

## 8. 后续

```text
1. 把高频被引论文补进本地库
2. 对 unresolved edges 做批量 DOI -> paper 解析
3. citations=0 时前端显示“暂无引用数据”
4. 前端 annotation / citation graph 页面
```
