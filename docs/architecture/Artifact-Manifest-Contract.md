# Runner Artifact Manifest Contract (B2)

> 状态：active（2026-12-15）  
> 范围：Nextflow / process_job 的 `result.json` 产物契约

## 1. 目录

runner job 目录：

```text
<job_root>/<runner_job_id>/
  job.json
  request.json
  params.json
  runner.log
  result.json
  results/...
```

## 2. result.json

```json
{
  "actual": {},
  "metrics": {"mapping_rate": 0.91},
  "artifacts": [
    {
      "path": "results/qc.tsv",
      "media_type": "text/tab-separated-values",
      "role": "output"
    }
  ],
  "error_code": "",
  "error_message": ""
}
```

规则：

```text
1. path 必须是 job 目录内的相对路径
2. 不扫描 work dir，只读取 manifest 白名单
3. sha256 由 SciPal 对实际文件计算
4. artifact_id 可省略，省略时由 sha256 生成
5. artifact 文件经 sink 写入 object store / artifact store
6. result.json 不存在时，process_job 写通用 result，artifact_refs 为空
```

## 3. 与 computed evidence 的关系

```text
ArtifactRef
  -> artifact_id + sha256 + media_type + role
  -> computed EvidenceRef
  -> human/arbitration claim
```

B2 只负责 artifact 收集；computed evidence 仍由 P0-3 的证据入口处理。
