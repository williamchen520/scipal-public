# SciPal SDD 改代码检查表

> 动手前看一遍，开 PR 前再看一遍。不要一次读完所有规则。

## 动手前

- [ ] 我只做**一个主题**
- [ ] 我读了这个主题相关的源码，不只看旧文档
- [ ] 我知道这次改的是哪一层：client / api / services / build / storage
- [ ] 如果改 `ARCHITECTURE.json`，我已拿到人类明确“批准修改”
- [ ] 如果改数据、schema、权限、租户、向量，我已做风险声明
- [ ] 如果升级 DSH，我已记录版本、备份 profile，并准备跑 bridge smoke

## 改的时候

- [ ] 没有绕过路由注册
- [ ] 没有把 SQLite 加回运行时
- [ ] 没有把 secret 写进代码
- [ ] 没有为了“跑通”去改契约或测试断言
- [ ] 没有扩大 PR 范围

## 改完

- [ ] `python scripts/validate_arch.py`
- [ ] `python scripts/export_routes.py --check`
- [ ] `python scripts/export_code_map.py --check`
- [ ] `python scripts/export_code_graph.py --check`
- [ ] `python scripts/check_import_boundaries.py --strict`
- [ ] `python scripts/check_spec_trace.py`
- [ ] 改 claim_* 表时，`python scripts/check_schema_parity.py` 通过
- [ ] 受影响的单元测试通过
- [ ] 全量 unittest 通过（本地使用 `--env-file deploy/.env.test --require-test-db`）
- [ ] 如果升级 DSH，`python scripts/dsh_bridge_smoke.py` 全绿

生成物 stale 时：

```bash
python scripts/export_routes.py --write
python scripts/export_code_map.py --write
python scripts/export_code_graph.py --write
```

## 开 PR

- [ ] 标题能一句话说明唯一主题
- [ ] PR 正文有 `## 0/1/2/3` 四节
- [ ] 写清风险领域
- [ ] 写清“我不确定/没检查”的内容
- [ ] 高风险项写了具体确认对象，不是“批准”
- [ ] 没有把红 check 说成通过

## 合并前

- [ ] 所有 check 都是 success / neutral / skipped
- [ ] physical-moat 变更已有 `governance-approved` 且 gate 绿
- [ ] 人类明确说了“批准合并”
- [ ] 我没有自己合并

## 出事后

不要写“下次注意”。写：

```text
docs/incidents/YYYY-MM-DD-slug.md
```

并新增一个检查或清单项。
