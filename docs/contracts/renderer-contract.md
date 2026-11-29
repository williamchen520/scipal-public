# Renderer Contract

> 版本：0.1（design）
> 日期：2026-11-29
> 状态：契约草案；现有路径登记差异
> 相关：`services/artifacts/renditions.py`、`pdf.py`、`manifest.py`

## 1. 原则

```text
canonical artifact = manifest + JSON payload + revisions
渲染产物 = 派生视图，不是仲裁输入
```

渲染器禁止写 claim/arbitration，只读 publication-gated artifact。

## 2. 接口

```text
render(
  artifact: canonical JSON,
  style: style params,
  version: renderer version
) -> {
  bytes: SVG/PNG/PDF/DOCX,
  media_type,
  metadata: {
    renderer_id,
    renderer_version,
    source_artifact_id,
    source_content_hash,
    style_hash
  }
}
```

## 3. 输入

必须：

```text
artifact_id
content_hash
publication gate PASS
payload JSON object
```

禁止：

```text
未过 publication gate 的 artifact
直接传 claim/arbitration 状态
自由文本替换 payload
```

## 4. 输出

```text
SVG / PNG / PDF / DOCX
+ metadata
+ renderer_id / version
```

渲染器必须可重复：

```text
同一 payload + style + version -> 同一 bytes
```

## 5. 版本共存

```text
fork 渲染器 = 新 renderer_id 或新 major version
原版保留可回退
不得覆盖旧 version 的 metadata
```

## 6. vendor 规范

```text
vendor/<name>/
  PROVENANCE.md
    upstream repo
    commit
    license
    local changes + reason
```

禁止：

```text
直接复制上游代码不写 PROVENANCE
改 vendor 代码不记录
```

## 7. 现有路径差异

```text
services/artifacts/renditions.py
  markdown/docx
services/artifacts/pdf.py
  PDF
```

差异：

```text
没有统一 Renderer protocol
没有 style_hash
没有 renderer version metadata
没有 SVG/PNG 输出
```

## 8. 迁移要求

```text
先加 Renderer protocol，不重写现有实现
现有 markdown/docx/pdf 登记为 legacy adapter
新增渲染器必须实现 protocol
```

## 9. 验收

```text
一个最小 renderer 只读本文档能实现
输出 metadata 完整
旧路径可回退
vendor 有 PROVENANCE
```
