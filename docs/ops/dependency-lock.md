# 依赖 lock

- `requirements.lock`：由 `uv pip compile --generate-hashes` 在 Python 3.12 下生成。
- `requirements.txt`：唯一运行时清单；所有 `>=` 已固定为 `==`。
- `.python-version`：3.12。
- CI：`pip install --dry-run -r requirements.txt` 做可解析性门禁。

## 例外：build 清单

`build_db/requirements-build.txt` 仍无法生成单一 lock：

- `mineru[core]` 固定 `pdfminer-six==20250506`
- `pdfplumber` 固定较旧的 `pdfminer-six`
- `grobid-client` 固定 `httpx==0.23.0`，与 `mineru` 的 gradio 冲突

这是上游包之间的硬冲突，不是本仓库能靠 pin 解决的。
当前离线建库环境尚未依赖这份 lock；在拆分 build 目标（parser / pdf / grobid）前，不伪造 lock。

## 验证

```bash
python -m pip install --dry-run --require-hashes --index-url https://pypi.org/simple -r requirements.lock
```
