# N3 计划表：薄插件层

> 阶段：N3  
> 状态：已完成  
> 依赖：N0  
> 目标：定义 ParserAdapter / ReviewGate / Sink 薄接口；内置适配器接入现有 lane；不做插件市场。

---

## 1. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| N3-1 | ParserAdapter | `parse(SourceRef) -> payload` |
| N3-2 | ReviewGate | `evaluate(payload) -> result` |
| N3-3 | Sink | `write(payload, context) -> result` |
| N3-4 | 注册表 | 内存 registry |
| N3-5 | 内置 | HTML/JATS parser，HTML gate，paper/code sink |
| N3-6 | 第三方 | 不做 entry point / market |
| N3-7 | 兼容 | 现有 lane 行为不变 |

---

## 2. 接口

```python
class ParserAdapter(Protocol):
    source_kind: str
    def parse(self, source: SourceRef) -> dict: ...

class ReviewGate(Protocol):
    def evaluate(self, payload: dict) -> Any: ...

class Sink(Protocol):
    def write(self, payload: dict, context: dict) -> dict: ...
```

---

## 3. 接入

```text
paper_lane html/jats
  -> registry.parser_for(kind)
  -> registry.gate_for(kind)
  -> registry.sink_for("paper")
```

PDF 仍走现有专用路径，不硬塞进薄接口。

---

## 4. 验收

```text
1. HTML adapter 可解析
2. JATS adapter 可解析
3. quality gate 可拒绝
4. registry 解析到内置实现
5. paper sink 调用 build_paper
6. 现有 lane 测试不回归
7. 不加载第三方插件
```

---

## 5. 验收结果

```text
HTML parser/gate/sink 接通
paper_import_3fe95c49a7b7 built
review draft
4 adapter tests + 11 lane tests
```

## 6. 不在 N3

```text
插件市场
entry points
远程插件
PDF parser 重构
```
