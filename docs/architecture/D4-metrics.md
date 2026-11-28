# D4 开发指标

> 日期：2026-11-16  
> 状态：工具完成；数据按窗口手动采集  
> 原则：取不到就是 null，不推断

---

## 1. 指标

```text
commits                 本地 git
merged_prs              GitHub API
size_sample             PR size 样本数
median/p90 PR size      仅样本
median/p90 lead time    opened -> merged
change_failure_rate     label-based
test_duration_seconds   手动/CI 传入
rollback_time_hours     无部署遥测 -> null
```

---

## 2. 命令

```bash
GH_TOKEN=... python scripts/dev_metrics.py --since-days 30 --sample-size 20
```

---

## 3. 当前一次结果

```text
window_days=30
commits=2389
merged_prs=998
size_sample=20
median_pr_size=223
p90_pr_size=1298
median_lead_time_hours=0.04
p90_lead_time_hours=0.24
failure_prs=0
change_failure_rate=0.0
test_duration_seconds=null
rollback_time_hours=null
```

注意：

```text
998 包含自动化/同步 PR
lead time 0.04h 说明大量自动合并
不能当作人工开发效率
```

---

## 4. 指标边界

```text
change_failure_rate 只看 label，不是部署失败率
rollback_time 没有部署/事故遥测，返回 null
test_duration 不自动推断
PR size 只对最近 N 个拉详情
```

---

## 5. 下一步

```text
D4.1 CI 记录 test duration
D4.2 部署/回滚事件表
D4.3 排除自动化 PR 的开发者口径
```

## 6. D4.1 CI test duration

```text
scripts/run_tests.py
  unittest discover
  artifacts/test-duration.json
  duration_seconds/status/pattern
```

`.github/workflows/pr.yml`：

```text
Unit tests (timed)
upload-artifact test-duration
```

`dev_metrics.py --test-duration-file ...` 读取。

---

## 7. D4.2 deploy/rollback events

```text
scripts/deploy_events.py
logs/deploy-events.jsonl
```

记录：

```bash
python scripts/deploy_events.py record --env staging --event deploy --version v1
python scripts/deploy_events.py record --env staging --event rollback --version v0
```

指标：

```text
deployments
rollbacks
unmatched_rollbacks
median_rollback_hours
p90_rollback_hours
```

没有事件就是 null，不是 0。
