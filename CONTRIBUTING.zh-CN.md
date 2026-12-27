[English](CONTRIBUTING.md) | **简体中文**

# 贡献指南（CONTRIBUTING）

欢迎参与 SciPal：bug 报告、设计反馈、文档修正和聚焦的 pull request 都欢迎。

开始在代码上工作前请先开 issue。这样我们可以确认问题、约定范围并避免重复工作。未经讨论的 PR 可能被关闭或要求先回到 issue。

最高优先级规则是根目录 [`.dsh_rules`](.dsh_rules)；本文件是面向人类的补充说明。

## 架构宪法（最高安全红线）

`ARCHITECTURE.json` 是系统宪法，**AI 只读**。

修改路由必须：

1. 在对话中输出拟修改 JSON、原因和影响面；
2. 等待人类明确回复 **“批准修改”**；
3. 收到批准后才写 `ARCHITECTURE.json`；新节点标 `"status": "planned"`；
4. 运行 `python scripts/validate_arch.py`；
5. 校验通过后才写 Flask 路由/handler，并再次校验。

如果测试失败是因为 Python 与 JSON 契约不一致，修 Python；**禁止反向修改 JSON 参数来跑通测试**。

修改 `ARCHITECTURE.json` 的 commit message 必须含 `[APPROVED_BY_HUMAN]`；由 `pre-commit` + `commit-msg` 钩子拦截。

不在 JSON 中的野路由会被拒绝。详见 [docs/开发流程规范.md](docs/开发流程规范.md)。

## 自动施工与 PR 审批

默认流程：需要时先提出 JSON 方案 → 实现 → `validate_arch.py` → 全量测试 → 建 PR。

- 测试失败自己修、自己重跑，直到通过；不要用删除测试、改断言或放宽阈值来“修绿”。
- 仅在循环报错、JSON 未获批准、核心鉴权/tenancy、不可逆数据操作、研究裁决、>300 行重构时停下来问。
- Worklog 只在 LARGE、研究裁决、事故/回滚、治理规则重写时必填；普通 PR 正文即可。
- PR 状态为 `Pending Review`；**只有人类明确回复“批准合并”才能合并**。AI 不自行 merge/squash/rebase。
- 净变更超过 300 行的 PR 标题标 `[LARGE]`，需要单独评审。

## 开始之前

- 阅读 [README](README.zh-CN.md) 和 [架构总览](ARCHITECTURE.md)。
- 阅读 [开发指南](docs/guides/DEVELOPER-GUIDE.md)、[扩展指南](docs/guides/EXTENSION-GUIDE.md) 和 [测试指南](docs/guides/TESTING.md)。
- 先搜索已有 issue 和 PR。
- Bug 报告请包含最小复现、期望结果、实际结果和环境（OS、Python 版本、数据库后端、模型 provider）。
- 功能请求请先描述问题和期望行为，再提出实现。

## 本地开发环境

```powershell
python -m venv venv_sciPal_py312
venv_sciPal_py312\Scripts\pip install -r requirements.txt
venv_sciPal_py312\Scripts\python.exe api_server.py
```

从仓库根目录运行测试：

```powershell
venv_sciPal_py312\Scripts\python.exe scripts\run_tests.py --suite unit
```

合并前运行完整本地门禁：

```powershell
venv_sciPal_py312\Scripts\python.exe scripts\local_merge_gate.py
```

小步迭代可用 `scripts/select_tests.py --base github/dev --run`；快路径不能替代合并门禁。`scripts/run_tests_guarded.py` 是 canonical runner 的止损包装，不是第二套 runner。

## Pull Request 规则

1. **一个 PR 只做一个主题。** 不要把重构、功能和无关格式改动混在一起。
2. **关联 issue。** PR 正文说明它解决什么问题。
3. **保持测试通过。** 行为变化要增加或更新测试；flaky 要解释原因，不要删除或静默 skip。
4. **遵循 PR 模板。** 使用 `.github/pull_request_template.md` 的全部章节，包括治理、证据和基准测试章节；纯文档改动可写“无指标变化”。
5. **不要硬编码路径。** 使用 `pathlib.Path` 和仓库相对路径；不提交机器绝对路径、凭据、`.env` 或数据库 dump。
6. **保留 provenance。** 涉及检索、解析、evidence、claims 或写库路径时，说明如何保留可追溯性。
7. **不要重写无关代码。** 小而可审阅的 diff 更容易合并。
8. **更新文档。** 公共 API、配置变量、路由、schema 或工作流变化时更新对应 Markdown。
9. **明确数据变化。** migration 要幂等，并说明回滚或验证计划。
10. **遵守许可证。** 贡献按 AGPL-3.0-only 接收。

## Commit Messages

使用短的祈使句标题，例如：

```text
fix: return 404 when a paper has no parsed sections
feat: add sentence-level source locators
docs: clarify PostgreSQL benchmark policy
```

原因不明显时补充正文。用 `Refs #123` 或 `Fixes #123` 关联 issue。

## Code Style

- Python 3.12，优先标准库。
- 优先小函数、显式输入输出。
- SQL 保持参数化；不要把用户输入拼进 SQL。
- 检索与证据逻辑保持确定、可测试。
- 不提交 secret、session cookie、私钥或生产连接串。
- 遵守现有模块边界；没有具体用例前不要引入新抽象。

## Documentation and Translation

- Markdown 可用中文或英文。
- 文档工作不要顺手翻译 `.py` 文件里的注释。
- 新建文档时从 `README.md`、`docs/guides/README.md` 或 `docs/README.md` 的相关索引入口链接。
- 开发流程以 [开发指南](docs/guides/DEVELOPER-GUIDE.md) 和根目录 `.dsh_rules` 为准。

## Review Process

测试通过后由维护者评审。评审会关注范围、边界情况、数据 provenance 和治理边界。评审意见用新 commit 处理，不要覆盖评审历史。

## Security

**不要**在公开 issue 报告安全漏洞；遵循 [SECURITY.md](SECURITY.md)。

## License

贡献即表示同意按 GNU Affero General Public License v3.0 only（AGPL-3.0-only）授权。见 [LICENSE](LICENSE)。

---

## 2026-11-12 增补：双库隔离与治理门禁

```text
scipal_core     用户 / 鉴权 / 项目 / 实验 / 笔记 / 任务
scipal_rebuild  论文 / 段落 / 句子 / 向量
```

规则：

```text
没有跨库外键
只用逻辑 ID
路由只能走 core_connection() 或 corpus_connection()
业务读不碰 scipal_rebuild
语料读不碰 scipal_core
```

### 最小权限与迁移

```text
core_app       业务/鉴权，无 DDL
corpus_reader  语料只读
corpus_writer  语料写入，无 DDL
app 启动       不得 CREATE/ALTER 表
插件建表       scripts/migrate_ingest_tracking.py（owner 角色）
```

### 生产环境校验

```text
SCIPAL_ENV=production
拒绝 loopback / 错库 DSN
必须有 SCIPAL_CORE_DSN 和 SCIPAL_PG_CORPUS_DSN
```

### 治理门禁

```powershell
python scripts/validate_arch.py
python scripts/check_boundaries.py --strict
python scripts/check_import_boundaries.py --strict
python scripts/contract_duplicate_guard.py
python scripts/schema_migration_guard.py
python scripts/migration_status.py --check
```
