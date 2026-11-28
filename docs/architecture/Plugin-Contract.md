# 插件契约（最小版）

> 日期：2026-11-17  
> 状态：SDK v1，data_sandbox 已迁入；manifest enabled=true 的插件默认加载  
> 实现：`plugins/sdk.py` / `plugins/registry.py`

---

## 1. 目标

```text
启用一个插件，核心能跑
禁用一个插件，核心仍能跑
删除一个插件，核心仍能跑
插件不 import core 内部模块
```

---

## 2. 目录

```text
plugins/
  sdk.py
  registry.py
  <plugin_id>/
    plugin.toml
    plugin.py
```

---

## 3. plugin.toml

```toml
id = "data_sandbox"
version = "0.1.0"
core_api = "1"
entrypoint = "plugins.data_sandbox.plugin:register"
enabled = true
description = "local data profile/aggregate/cloud gate"
```

规则：

```text
id        小写字母/数字/下划线，2-64
version   插件版本
core_api  必须与核心兼容，当前 "1"
entrypoint module:callable
```

---

## 4. 入口

```python
def register(ctx):
    bp = Blueprint("data", __name__, url_prefix="/api/data")
    # routes...
    return bp
```

`ctx`：

```text
app
root
manifest
```

返回值：

```text
Blueprint  -> 核心注册
None       -> 插件自己处理注册
```

---

## 5. 生命周期

```text
启用   manifest enabled=true，或 SCIPAL_PLUGINS 显式包含
禁用   SCIPAL_PLUGINS=none；或从列表移除
卸载   删除 plugins/<id> + 重启
```

卸载要求：

```text
核心不 import 插件
插件不 import core 内部
删除目录后核心可启动
路由消失
表/任务/定时器可清理
```

---

## 6. 边界

禁止：

```text
from services.* import 内部实现
from routes.* import 内部实现
修改 core 全局变量
依赖 core 私有函数
```

允许：

```text
公开 HTTP API
plugin context
自己的目录/表/任务
```

---

## 7. 测试

```text
manifest 校验
启用后路由存在
禁用后路由 404
错误 core_api 拒绝加载
```

不测试：

```text
热卸载（Flask 不支持安全反注册，禁用=重启）
```

---

## 8. 第一个真实验证：data_sandbox

已完成：

```text
plugins/data_sandbox/
  plugin.toml
  plugin.py
  routes.py
  audit.py / policy.py / session.py / store.py
```

已验证：

```text
默认加载 -> /api/data 可用，304 routes
SCIPAL_PLUGINS=none -> 274 routes，/api/data 不在 url_map
api_server 不再 import routes.data
```

删除目录后的启动验证：

```text
见 PR 记录；核心不依赖插件实现
```

## 9. 部署验证（2026-11-17）

```text
app rebuilt
PLUGINS_LOADED data_sandbox
/login 200
/api/data/session 200
/api/data/projects 200
/api/code/libraries 200
```

结论：

```text
插件默认加载在部署环境生效
不是只在测试进程生效
```

## 10. 边界门禁

```text
scripts/check_plugins.py
  manifest 可解析
  entrypoint 文件存在
  禁止 import services / routes / build_db / code_rag / mcp_server
```

插件唯一可依赖的核心适配层：

```text
plugins.api
  pg_connection
```

接入：

```text
local_gate
arch-guard
```

这样“可卸载”不是口头承诺，而是 CI 检查。

---

作者指南：[Plugin-Authoring.md](Plugin-Authoring.md)
