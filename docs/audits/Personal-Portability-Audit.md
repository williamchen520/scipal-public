# Personal Portability Audit（P0.1）

命令行审计：

```bash
python scripts/portability_audit.py
```

## 硬编码绝对路径

扫描 `services/` `routes/` `config/` Python 源码，目标结果：

```text
absolute_path_hits: []
```

运行时代码的路径来自 `config/paths.py` 的 `PROJECT_ROOT` 或 env，不依赖
Windows drive / 用户 home / `/workspace`。

## 数据与目录默认值

| 变量 | 默认值 | 说明 |
|---|---|---|
| `SCIPAL_DATA_DIR` | `data/` | SQLite/工作区数据 |
| `SCIPAL_DOCUMENTS_DIR` | `documents/` | 本地论文 PDF |
| `SCIPAL_XML_DIR` | `documents_xml/` | PubMed/JATS XML |
| `SCIPAL_LOGS_DIR` | `logs/` | 运行日志/trace |
| `SCIPAL_MODELS_DIR` | `models/` | 本地 embedding/rerank 模型 |
| `SCIPAL_DB_PATH` | `data/research.db` | 本地 SQLite |
| `SCIPAL_CHROMA_PATH` | `data/chroma` | 本地向量库 |
| `SCIPAL_RAG_SIGNING_KEY` | `data/rag_signing_key.pem` | RAG 签名私钥，可覆盖 |

## 本地服务与模型依赖

| 依赖 | env | 替代/说明 |
|---|---|---|
| PostgreSQL | `SCIPAL_PG_DSN` / `SCIPAL_CORE_DSN` | 对应用专用 DSN |
| CodeRAG DB | `SCIPAL_CODE_READ_DSN` | 独立 code DB |
| Ollama | `SCIPAL_LLM_HOST` / `SCIPAL_LLM_PROVIDER` | 本地默认 `http://localhost:11434` |
| Code API | `SCIPAL_CODE_API_URL` | 容器默认 `http://code-api:5010` |
| TES | `SCIPAL_HPC_TES_URL` / `SCIPAL_HPC_TES_TOKEN` | 可选外部调度 |
| Slurm | `SCIPAL_HPC_SBATCH_BIN` 等 | 可选本地调度器 |

## 数据/外部目录

```text
data/          由 SCIPAL_DATA_DIR 替换
documents/     由 SCIPAL_DOCUMENTS_DIR 替换
documents_xml/ 由 SCIPAL_XML_DIR 替换
logs/          由 SCIPAL_LOGS_DIR 替换
models/        由 SCIPAL_MODELS_DIR 替换
```

外部可选服务：

```text
Protocols.io  SCIPAL_PROTOCOLS_IO_TOKEN / SCIPAL_PROTOCOLS_IO_ENABLED
NCBI / PubMed 在线检索为 opt-in，依赖外部网络
```

## 密钥

```text
密钥只从环境变量读取；.env.example 只包含 placeholder / 空值。
真实 API key / DSN / token 不应进入仓库。
```

## 当前结论

P0.1 的运行时路径与外部依赖已列明；未发现 runtime 源码中的硬编码绝对路径。
