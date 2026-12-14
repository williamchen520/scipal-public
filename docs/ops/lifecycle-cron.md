# 生命周期定时任务

`deploy/docker-compose.yml` 的 `lifecycle-cron` 每天执行：

```text
python scripts/purge_papers.py --days $SCIPAL_PAPER_RETENTION_DAYS
python scripts/check_retractions.py --limit 200
```

## purge

- 默认 90 天，读 `SCIPAL_PAPER_RETENTION_DAYS`
- 删除 `papers` 及关联语料行、PDF、XML
- 先 `--dry-run` 验证候选数再上线

## retraction

- 扫描 `papers.doi`，调用 OpenAlex / Crossref 的撤稿标记
- 命中后写 `paper_flags` 并同步 `papers.retracted`
- `--limit` 控制单次请求量，避免 API 压力

## 注意

`purge_papers.py` 会真实删除文件；首次上线先注释掉该行跑一周 retraction。
