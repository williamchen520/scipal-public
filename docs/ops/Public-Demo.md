# Public Demo（P0.4）

不依赖私有数据或网络的最小公开 demo：

```bash
python scripts/public_demo.py
```

它使用：

```text
eval/plugins/demo_cases.json  公开的 echo 插件 demo cases
scripts/scanpy_pbmc3k_step.py PBMC3K 公共工作流脚本
services/runtime/scanpy_workflow.py 公共工作流合同
```

输出：

```text
public_demo_cases
pbmc3k_workflow_contract
pbmc3k_step_script
code_workbench_hero_recorded
hidden_parameter_case
scanpy_pbmc3k_recorded
private_data_required = false
optional_backends:
  bm25     sqlite FTS5 / optional backend
  paradedb optional, not required
```

PBMC3K 实际执行需要独立的 Scanpy 环境和公共数据：

```bash
sc.datasets.pbmc3k()
```

当前主 SciPal venv 不要求安装 Scanpy；demo 初始化只验证公开工作流合同与脚本存在。

The public demo now also replays the recorded Code Workbench Hero Case result
and the recorded PBMC3K result, and runs the deterministic hidden-parameter
extraction case. It does not run the Docker sandbox or Scanpy itself inside
this offline demo.
