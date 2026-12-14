# 依赖 lock

- `requirements.lock`：由 `uv pip compile --generate-hashes` 在 Python 3.12 下生成。
- `requirements.txt`：唯一运行时清单；所有 `>=` 已固定为 `==`。
- `.python-version`：3.12。
- CI：`pip install --dry-run -r requirements.txt` 做可解析性门禁。

## Build 清单：按目标拆分

`build_db/requirements-build.txt` 不再作为单一安装清单，因为：

- `mineru[core]` 固定 `pdfminer-six==20250506`
- `pdfplumber` 固定较旧的 `pdfminer-six`
- `grobid-client` 固定 `httpx==0.23.0`，与 `mineru` 的 gradio 冲突

现在拆成三组，各自有带哈希的 lock：

```text
build_db/requirements-mineru.txt -> requirements-mineru.lock
build_db/requirements-pdf.txt    -> requirements-pdf.lock
build_db/requirements-grobid.txt -> requirements-grobid.lock
```

同一环境不要同时安装 mineru 与 pdfplumber/grobid 组。

## 验证

```bash
python -m pip install --dry-run --require-hashes --index-url https://pypi.org/simple -r requirements.lock
```
