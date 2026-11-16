# 插件契约（最小版）

> 日期：2026-11-17  
> 状态：SDK v1，默认不加载插件  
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
启用   SCIPAL_PLUGINS=data_sandbox
禁用   从 SCIPAL_PLUGINS 移除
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

## 8. 第一个真实验证

候选：

```text
data_sandbox
```

原因：

```text
已有独立 services/data_sandbox
路由集中在 routes/data.py
无跨领域深依赖
```

步骤：

```text
1. 移入 plugins/data_sandbox
2. 保留 /api/data 路由与响应
3. 从 api_server 移除直接注册
4. 开启/禁用各测一次
5. 删除目录后核心启动
```

在完成这一步之前：

```text
不宣称“已插件化 data”
只说“SDK 可加载插件”
```
