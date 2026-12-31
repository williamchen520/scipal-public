# SciPal V33.98 — B1–B4 Security Hardening (Release Notes Candidate)

> 发布说明候选，日期：2026-12-29。
> 收口基线：`fa9da2c3`（NS-08 合并后）。
> 状态：dev 已收口；**未修改 VERSION、未创建 tag、未归档 Zenodo**，正式发布范围待人类确认。
> Related: [B1–B4 Consolidated Regression](../audits/2026-12-29-b1-b4-consolidated-regression.md)、[V33.97](Project-V33.97.md)

## Identifiers

```text
Candidate build:  V33.98
Current VERSION:  V33.97（本候选未修改）
Baseline dev:     fa9da2c3
Tag:              未创建
Zenodo DOI:       未变更（当前已归档 v0.1.5-preview / 10.5281/zenodo.25687510）
Source commit:    待正式发布时固定
```

## 主题

V33.98 候选汇总 B1–B4 安全/授权/数据边界修复，以及 B4 收口后的
NS-01 至 NS-09：分支安全、生成物同步、共享限流、公共错误响应层、
旧配置清理、门禁发布健壮性与整体回归。目标是在不放宽人工审批与
本地 gate 权威的前提下，减少跨 worker、跨工作区和跨层入口的残余风险。

## B1–B4 修复项 → PR 映射

### B1

| PR | 主题 | 覆盖项 |
|---|---|---|
| #2286 | HANDOVER prompt/secret guard 覆盖（B1 前置） | LLM 出口 secret 脱敏/注入阻断；检索 evidence `wrap_untrusted` |
| #2287 | B1 授权链与 grounded refusal | H-3 目标工作区实时授权、F-1 桌面令牌写权限、F-3 内部 agent membership、M-11 旧会话降权、F-4 拒答分支初始化 |

### B2

| PR | 主题 | 覆盖项 |
|---|---|---|
| #2288 | PMC 下载链与 ingest worker 加固 | 下载/导入链失败处理、边界与幂等 |
| #2289 | 项目 env 加载与 PostgreSQL 启动预检 | 启动预检、项目 env |
| #2290 | MCP 评估治理与论文导入根目录 | 评估治理、导入根目录边界 |
| #2291 | agentic search 工作区可见性 | 仅检索可见工作区论文 |
| #2292 | 非回环下关闭鉴权 fail-fast | 开发模式边界 |
| #2293 | PyMuPDF 升级 1.28.2 | 运行时依赖安全升级 |
| #2294 | 登录限流原子化/跨 worker 共享 | PostgreSQL 原子限流 |
| #2295 | 异步任务 owner/workspace 归属 | 任务作用域 |
| #2296 | 服务端签发 evidence 快照核验 | 引用核验服务端快照 |
| #2297 | watch profile/run/paper 归属 | 工作区/owner 隔离 |

### B3

| PR | 主题 | 覆盖项 |
|---|---|---|
| #2298 | OA PDF SSRF-safe 下载 | 外链下载经安全抓取器 |
| #2299 | watch interval 校验与 PostgreSQL 强制 | 写入边界、PG-only |
| #2300 | API 默认绑定回环 | 默认网络暴露面 |
| #2301 | 桌面会话不在 URL 传 token | 会话交换安全 |
| #2302 | Web 容器非 root 运行 | 容器运行身份 |

### B4

| PR | 主题 | 覆盖项与结果 |
|---|---|---|
| #2303 | B4 安全第一批 | M-6 安全响应头、L-1 watch UPDATE 白名单、L-4 安全抓取、L-10/L-16 安全比较、L-12 最小匿名 health |
| #2304 | MCP 批次 | L-17 路径/查询编码、L-18 人类审批指引、L-20 env 统一/删除旧 server、MCP 端口对齐 |
| #2305 | 参数/密钥/操作者 | L-25 agentic 参数 400、L-14 占位/过短密钥启动失败、L-13 Principal 身份 |
| #2306 | watch 批次 | L-26 exclude 期刊生效、L-28 watch 异常通用文案/ topics 显式刷新与限频 |
| #2307 | 上传校验 | L-9 上传/本地导入内容校验（PDF 魔数、XML/HTML 危险声明）、失败批次清理 |
| #2308 | CSRF 默认强制 | L-5 默认开启，显式 `0` 才能关闭 |
| #2309 | CSRF 兼容修复 | L-5 旧版 25 个页面注入 fetch 包装器，自动补 `X-CSRF-Token` |
| #2310 | watch 配置校验 | L-27 profile/feedback 服务层校验、历史非法值回退 |
| #2311 | LLM 导出策略 | L-15 按实际 host/DNS 地址判断云端/本地 |
| #2312 | Code-RAG 默认鉴权 | L-19 缺 token fail-closed、workspace 默认必填 |
| #2313 | 接口限流 | L-7 QA/多跳/综述入口按操作者限流，返回 429 + Retry-After |
| #2314 | fallback 来源 | L-23 QA 无引用兜底来源透传 `fallback` 标记 |
| #2315 | 综述身份 | L-22 reviewer/editor 取服务端主体，忽略客户端伪造值 |
| #2316 | 错误文案 | L-6 收敛 32 处 5xx 异常原文，清理代理/沙箱及嵌套错误 |
| #2317 | 旧版前端安全 | L-21 人工令牌移除 sessionStorage 持久化，修复 trace/compare/viewer 转义 |
| #2318 | 重试覆盖策略 | L-24 统一 LLM `max_retries` 参数/环境变量优先级与边界 |

### B4 收口与 NS-01–NS-09

| PR | 事项 | 结果 |
|---|---|---|
| #2319 | B4 复盘与下一步计划表 | 建立 NS-01–NS-09 跟踪 |
| #2320 | NS-02 旧版前端浏览器 smoke | 4 条 Playwright/Chromium 安全路径通过 |
| #2321 | NS-03 生成物/计数统一同步 | `sync_generated.py` 写/检入口 + `local_ci` 预检 |
| #2322 | NS-05 共享限流存储 | QA/综述限流复用 PostgreSQL 表（scope=`llm_rate`），故障 503 |
| #2323 | NS-04 分支安全固化 | pre-commit 拒绝 `dev`/`master`/`main` 提交 + 恢复文档 |
| #2324 | NS-06 公共错误响应层 | 4xx 业务原文保留、5xx/非法状态固定文案、嵌套字段脱敏 + 静态扫描 |
| #2325 | NS-07 watch 历史非法配置清理 | 154 迁移备份+规范化（public/lib_ws_default）、GET 读侧兜底、回滚脚本 |
| #2326 | NS-08 门禁/发布脚本健壮性 | 共享重试/超时请求、评论/状态去重、merge 回读恢复、`--text` 输出 |
| NS-01 | L-24 语义确认 | 仅指 LLM 重试覆盖策略；导入重试覆盖不在范围，无代码改动 |
| NS-09 | 本发布说明与整体回归 | 本文档 + 整体回归报告（文档 PR） |

## 最终指标（dev `fa9da2c3`）

```text
unit/integration tests: 3374（0 skipped，完整 local CI / local merge gate）
code budget:            130382 / warning 150000 / limit 175000
locked migrations:      155
endpoint paths:         462
route+method:           476
blueprint groups:       43
Playwright/Chromium:    4 passed（legacy-security.spec.js）
```

## 验证

```text
full local CI          LOCAL_CI_OK（3374 tests，NS-08 head 4542762e）
local merge gate       LOCAL_MERGE_GATE_OK commit=4542762e tests=3374
B4 收口前基线          3337 tests / budget 130085 / migrations 154（PR #2319）
NS-02 browser smoke    4 passed（重新运行于 NS-09 收口）
gate publish 实测      首次 comment=posted/status=posted；二次均为 skipped
migration lock         155 migrations, errors=0
insert idempotency     OK（NS-07 备份 INSERT 加 ON CONFLICT）
```

## 条件与已知边界

```text
L-7  限流：QA/综述限流在配置 PostgreSQL 限流存储时使用共享表
      public.login_rate_limits（scope=llm_rate）；共享存储故障 fail-closed 503；
      无 DSN/测试保留进程内回退。真实多 worker/PG 需 env-gated/运维验证。
L-19 Code-RAG 默认鉴权：缺 token 时 fail-closed（含 /health 返回 503）；
      自定义部署必须配置 SCIPAL_INTERNAL_TOKEN 并确认 workspace 绑定。
L-24 语义：仅统一 LLM max_retries 的参数/环境变量优先级与边界；
      “导入重试覆盖已有数据”不是本项范围（NS-01 已确认）。
L-6/NS-06 文案：显式领域校验的 4xx 业务原文保留；5xx/非法状态固定 fallback，
      嵌套 error/detail/message 等字段递归替换；宽泛 except Exception 只能
      返回字面量；4xx 仍可能包含用户输入（原产品语义）。
L-21/NS-02 前端：人工令牌不持久化、三处转义修复、4 条浏览器 smoke 通过；
      同页 XSS 仍可读输入框，内联 onclick 未全面清理；浏览器 E2E 不在默认
      Python local_ci 中，需手工运行。
L-27/NS-07 历史数据：迁移 154 备份并规范化 public 与 lib_ws_default 的历史
      watch profile 非法值；GET 读侧同时规范化；回滚脚本默认 dry-run。
      真实 PG 应用/回滚需在有 DSN 的运维环境执行（本轮仅单元/静态验证）。
NS-03：实时文档计数/预算由 sync_generated.py 同步；历史文档不自动改写。
NS-04：pre-commit guard 需 core.hooksPath=.githooks；--no-verify 或显式环境
      变量可绕过，不是安全边界；服务端分支保护仍为权威。
NS-08：写操作不盲目重试；评论/状态先查重，merge 超时回读 PR；真实 GitHub
      网络抖动下的恢复仍需运维观察。
H-1：按 D-18 延期，未轮换、未输出密钥/DSN。
研究预览，不是生产服务；不用于临床或受监管决策。
```

## 发布范围确认（人类 gate）

- [ ] 人类确认 V33.98 版本号、发布范围与对外说明；
- [ ] 正式发布前运行 `scripts/release_preflight.py`、生成 source snapshot；
- [ ] 由人类按发布流程决定 tag/Zenodo/镜像版本；
- 本候选**不自动**修改 VERSION、不打 tag、不发布归档、不自动合并。
