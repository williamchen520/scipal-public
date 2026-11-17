# 引用完整性插件

> 日期：2026-11-17  
> 状态：v0.1，默认关闭  
> 类型：可选插件，不进入 core

---

## 1. 解决什么

```text
DOI 是否存在
PMID 是否存在
标题/年份/第一作者/期刊是否与本地元数据一致
Crossref 是否标记撤稿
```

不做：

```text
不判断论文结论真假
不替代同行评审
不自动修改参考文献
不完全覆盖 Retraction Watch
```

---

## 2. 启用

```text
SCIPAL_PLUGINS=data_sandbox,citation_integrity
```

只启用引用插件：

```text
SCIPAL_PLUGINS=citation_integrity
```

这会关闭默认的 data_sandbox。

---

## 3. API

```text
GET  /api/citation-integrity/health
POST /api/citation-integrity/check
POST /api/citation-integrity/check-batch
```

单条：

```json
{
  "doi": "10.1000/abc",
  "title": "A study",
  "year": 2020,
  "authors": ["Jane Smith"],
  "journal": "Journal of Tests"
}
```

返回：

```json
{
  "status": "verified",
  "issues": [],
  "resolved": {
    "source": "crossref",
    "doi": "10.1000/abc",
    "title": "A study",
    "year": "2020",
    "journal": "Journal of Tests",
    "retracted": false,
    "retraction_status": "not_flagged",
    "retraction_source": "crossref-update-to"
  }
}
```

状态：

```text
verified     有 DOI/PMID，元数据一致，Crossref 未标记撤稿
mismatch     有差异
retracted    Crossref update-to 明确标记撤稿
not_found    两个源都找不到
error        网络/接口错误
unverifiable 没有 DOI/PMID
```

---

## 4. 数据源

```text
Crossref REST API
NCBI PubMed E-utilities
```

撤稿判断只使用 Crossref `update-to` 的 `retraction` 类型。

语义：

```text
flagged      Crossref 明确标记撤稿
not_flagged  Crossref 没有标记；不等于“确认未撤稿”
unknown      PubMed fallback，未做撤稿检查
```

限制：

```text
不是完整 Retraction Watch
不覆盖所有出版商更正
没有缓存/速率配额
批量最多 20 条
```

---

## 5. 边界

```text
不调用 LLM
不写数据库
不自动改引用
不访问用户提供的任意 URL
只拼 Crossref/PubMed 固定地址
```

插件只依赖：

```text
flask
plugins.citation_integrity.*
```

`check_plugins.py` 已验证无 core 内部 import。

---

## 6. 测试

```text
tests/test_citation_integrity.py
  DOI 规范化
  verified
  mismatch
  retracted
  PubMed fallback
  unverifiable
  route
```

---

## 7. 后续

```text
1. 接 review 的 references 批量核验
2. 加磁盘缓存/限速
3. 加 OpenAlex/Retraction Watch
4. 加 MCP tool
```

现在不能宣称：

```text
“所有引用都已核实”
```

只能宣称：

```text
“对 DOI/PMID 做了可复现的元数据核验”
```

## 8. 真实网络核验（2026-11-17）

```text
10.1038/s41586-020-2649-2  verified   crossref  2.09s
same DOI, year 1999       mismatch   1 issue
10.1007/s11277-021-09072-0 retracted  retraction-watch + publisher
PMID 33301246             verified   pubmed
10.9999/does-not-exist    not_found
```

重要限制：

```text
Wakefield DOI 10.1016/S0140-6736(97)11096-0
Crossref 未返回 update-to
-> verified + retraction_status=not_flagged
不是“确认未撤稿”
```

所以 API 不再用单一 `retracted=false` 表示安全。

## 9. 部署环境批量核验（2026-11-17）

```text
SCIPAL_PLUGINS=data_sandbox,citation_integrity
PLUGINS_LOADED citation_integrity,data_sandbox
```

HTTP：

```text
login 200
/api/citation-integrity/health 200
check-batch 200, 4.46s
```

4 条结果：

```text
NumPy DOI                  verified / not_flagged
NumPy DOI, year=1999       mismatch / not_flagged
10.1007/s11277...          retracted / flagged
PMID 33301246              verified / unknown
```

插件路由不计入 core 的 304 route+method manifest；启用后由插件动态注册。

## 10. 缓存

```text
内存 TTL cache
SCIPAL_CITATION_CACHE_TTL=3600
最多 1000 条
只缓存成功解析
不缓存 not_found/error
```

没有 Redis/跨进程共享；多 worker 各自缓存。

## 11. Review 页面接入

```text
frontend/reviews.html
  参考文献表新增“核验”列
  “核验引用”按钮
  POST /api/citation-integrity/check-batch
```

插件未启用时：

```text
按钮请求 404/503
页面提示“引用核验不可用”
不影响综述生成和下载
```

core 不 import 插件；前端只走 HTTP API。

## 12. 部署验证（2026-11-17）

```text
app rebuilt
/reviews.html contains verify-refs-btn
contains /api/citation-integrity/check-batch
contains data-ref-check
```

HTTP：

```text
login 200
check-batch 200
[verified, retracted]
```

未完成：

```text
没有真实浏览器点击
没有生成一篇新综述后点核验
插件关闭时的 UI 降级只有静态代码路径
```

所以只能说：

```text
页面入口和 API 已部署
完整浏览器交互待验收
```
