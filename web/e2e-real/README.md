# Real backend E2E

真实 Flask + 真实 PostgreSQL + 构建后的 web，不使用 API mock。

## 前置

```text
Python 3.12 + 项目依赖
Node 22 + web/node_modules
PostgreSQL 16 + pgvector
```

环境变量：

```text
SCIPAL_CORE_DSN
SCIPAL_PG_OWNER_DSN
SCIPAL_PG_CORPUS_DSN   # 通常指向 corpus 库
```

`papers` 表需要有：

```text
license / license_source / content_version
uploaded_by
retracted / retraction_source
```

## 运行

```bash
cd web
npm run build
npm run test:e2e:real
```

脚本会：

```text
启动真实 Flask（127.0.0.1:5001）
启动静态服务 + /api 代理（127.0.0.1:4176）
用 SCIPAL_API_TOKEN=e2e-token 注入 Bearer
打开 /papers，校验 auth/me、health、papers
```

## 不放进普通 CI

真实 E2E 依赖本机 PostgreSQL 和语料库，默认不进 `web.yml`。
需要单独的 runner 或 CI job 才能开启。
## LLM 配置

真实 QA 使用 DeepSeek OpenAI 兼容接口。本地密钥放在：

```text
D:\sciPal\.env.llm.local
```

文件已被 `.gitignore` 忽略，不会提交。

```ini
SCIPAL_LLM_PROVIDER=openai
SCIPAL_LLM_BASE_URL=https://api.deepseek.com/v1
SCIPAL_LLM_MODEL=deepseek-chat
SCIPAL_LLM_LIGHT_MODEL=deepseek-chat
SCIPAL_LLM_API_KEY=sk-...
```

`scripts/web_e2e_server.py` 启动时会自动加载该文件里的 `SCIPAL_LLM_*`。
