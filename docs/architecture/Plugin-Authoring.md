# 插件作者指南（外部）

> 日期：2026-11-17  
> 状态：v1 脚手架  
> 目标：让外部开发者不用猜 manifest / entrypoint / 边界

---

## 1. 生成

```bash
python scripts/new_plugin.py --legacy --id my_plugin
```

这是 legacy Flask 插件脚手架；新工具/运行时插件请使用默认 SDK 布局并阅读
`Plugin-SDK.md`。

生成：

```text
plugins/my_plugin/
  plugin.toml
  plugin.py
  __init__.py
```

默认：

```text
enabled = false
```

不会自动加载。

---

## 2. 修改

```toml
id = "my_plugin"
version = "0.1.0"
core_api = "1"
entrypoint = "plugins.my_plugin.plugin:register"
enabled = false
description = "..."
```

入口：

```python
def register(ctx):
    bp = Blueprint("my_plugin", __name__, url_prefix="/api/my_plugin")
    return bp
```

---

## 3. 边界

禁止：

```text
import services.*
import routes.*
import code_rag.*
import build_db.*
import mcp_server.*
```

允许：

```text
flask
numpy / 标准库
plugins.api
自己的包
```

检查：

```bash
python scripts/check_plugins.py
```

---

## 4. 启用 / 禁用 / 删除

```text
启用：manifest enabled=true，或 SCIPAL_PLUGINS=my_plugin
禁用：SCIPAL_PLUGINS=none
删除：删除 plugins/my_plugin + 重启
```

验证：

```text
不加载 -> 核心启动
删除 -> 核心启动
```

---

## 5. 测试

最少：

```text
manifest 可解析
entrypoint 可 import
启用后路由存在
禁用后 404
插件不 import core 内部
```

---

## 6. 不要做

```text
不要直接改 core 全局变量
不要依赖 core 私有函数
不要自动写入生产库
不要热卸载（重启）
```

---

## 7. 一句话

```text
插件是可选能力
不是 core 的分身
```
