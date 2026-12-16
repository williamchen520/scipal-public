# SciPal Personal Edition 打磨计划表

> 日期：2026-12-17  
> 状态：planning / 未实现  
> 范围：Personal / Solo 版本；Enterprise 版本暂不开发  
> 前置约定：Personal 仓库继续使用当前 `sci-pal`；`scipal-enterprise` 保持空仓库，待 Personal baseline 稳定后再导入。

---

## 0. 固定架构约束

以下约束不因 Personal 优化而改变：

```text
1. SciPal 是 Agent 管理平台 / 运行时宿主，不是把 RAG 和 Agent 写死在核心里的单体。
2. 文献 RAG 是插件；生信 Agent 是插件；其他 Agent / RAG 也按插件接入。
3. 每个插件可以独立配置模型 provider / model / API key；
   文献 RAG 和生信 Agent 可以使用不同的大模型 API，不要求共用同一个模型。
4. 审计链横跨所有 Agent / RAG / 插件；
   插件不能绕过审计，不能在关闭审计的情况下运行。
5. 审计事件记录 plugin_id / run_id / evidence_refs / model 调用元数据；
   不把 API key 或原始敏感数据写进审计。
6. DSH 是维护者的构建工具，不是运行时插件，也不是运行时依赖。
7. Personal 模式允许一个 human owner 持有多个角色；
   Agent 永远不能自批。
```

### 0.1 插件模型 API 边界

```text
Literature RAG 插件
  model_provider: 独立配置
  model_id: 独立配置
  api_key_ref: 独立 secret 引用
  retrieval/index: 独立实例

Bio Agent 插件
  model_provider: 独立配置
  model_id: 独立配置
  api_key_ref: 独立 secret 引用
  tool/runtime: 独立执行配置

Audit Chain
  横跨 Literature RAG / Bio Agent / 其他插件
  记录插件身份、模型调用摘要、证据引用、人工决定
  不持有模型 API key
```

---

## 1. Personal 版本目标

Personal 版本服务：

```text
一个研究者 / 生信开发者 / 算法开发者
在自己的机器或小团队环境里
用 DSH 持续扩展工具
用 SciPal 管理方案、数据边界、执行、证据、仲裁和审计
```

目标不是把所有企业能力放进 Personal，而是让 Personal 小而完整、可迁移、可长期运行。

---

## 2. 计划表

| ID | 优先级 | 工作流 | 交付物 | 验收标准 | 状态 |
|---|---|---|---|---|---|
| P0.1 | P0 | 可搬迁审计 | 列出所有硬编码路径、外部目录、env、数据、模型和本地服务依赖 | 每一项有替代配置或明确说明 | PENDING |
| P0.2 | P0 | 配置模板 | `.env.example`、路径配置、模型/插件配置说明 | 不把密钥写进仓库；新机器可生成配置 | PENDING |
| P0.3 | P0 | Bootstrap / 启动 | 一键安装检查、启动、doctor、最小 smoke 脚本 | 新机器按文档可启动 Personal | PENDING |
| P0.4 | P0 | 公开数据初始化 | PBMC3K/public demo、可选 BM25/ParadeDB、最小数据集 | 不依赖私有数据也能跑通 demo | PENDING |
| P0.5 | P0 | 插件模型配置 | 插件 manifest 支持独立 provider/model/api_key_ref；Literature RAG 与 Bio Agent 分开配置 | 两个插件可分别指向不同模型 API | PENDING |
| P0.6 | P0 | 插件审计验证 | 审计事件包含 plugin_id / run_id / model 摘要 / evidence_refs；插件不能绕过 | 两个插件运行均留下审计；不记录密钥 | PENDING |
| P0.7 | P0 | 干净机器 smoke | 从代码 clone 到启动并跑通一个 public case | 新机器不需要当前机器的本地文件 | PENDING |
| P1.1 | P1 | Personal self-approval | 明确 owner 可自批的动作、标记方式、审计字段；Agent 不可自批 | 本地研究审批有显式 `personal_self_approval` 标记 | PENDING |
| P1.2 | P1 | DSH 插件闭环 | 用 DSH 改一个真实小工具或巡检器规则：patch / tests / candidate release | 一次真实 Personal 插件闭环可复现 | PENDING |
| P1.3 | P1 | 数据与备份 | Personal 数据库/工作区备份、恢复和配置备份流程 | 可恢复；恢复后证据/审计不变 | PENDING |
| P2.1 | P2 | 索引新鲜度 | code index 的 revalidation / forced reindex 策略 | 不改 created_at 也能明确“已验证/过期” | PENDING |
| P2.2 | P2 | Personal UI 文案 | `Personal Owner / Maintainer` 身份与 Code Workbench 说明 | Personal 用户看得懂自己是 owner，不误认企业角色 | PENDING |
| P2.3 | P2 | 运行手册 | 启动、升级、回退、模型/插件配置、常见故障 | 一个超级个体可以自助维护 | PENDING |
| P2.4 | P2 | baseline tag | 达到条件后打 Personal baseline tag | tag 可复现、可迁移、可后续 fork Enterprise | PENDING |

---

## 3. 实施顺序

```text
第一阶段：P0
  P0.1 可搬迁审计
    -> P0.2 配置模板
    -> P0.3 Bootstrap / 启动
    -> P0.4 公开数据初始化
    -> P0.5 插件模型配置
    -> P0.6 插件审计验证
    -> P0.7 干净机器 smoke

第二阶段：P1
  P1.1 Personal self-approval
  P1.2 DSH 插件闭环
  P1.3 备份恢复

第三阶段：P2
  P2.1 索引新鲜度
  P2.2 Personal UI 文案
  P2.3 运行手册
  P2.4 baseline tag
```

---

## 4. Personal 完成定义

满足以下条件，Personal 才算一个可迁移 baseline：

```text
在干净机器上：
  clone 后可以启动；
  不依赖当前机器的 G:\ 路径、密钥和未跟踪文件；
  可以运行一个公开数据 demo；
  可以读取 literature RAG 和 bio agent 两个插件；
  两个插件可以使用不同的模型 API；
  所有插件动作都进入同一条审计链；
  DSH 不在时运行时仍可工作；
  DSH 可用时能完成一次工具/规则修改；
  报告、证据、审批、备份均可追溯；
  Personal owner 的自批有明确标记，Agent 不能自批。
```

满足后：

```text
打 Personal baseline tag
  -> 推送 Personal 仓库
  -> 再按 E0 流程从 baseline 导入 scipal-enterprise
```

---

## 5. 明确不做

```text
不开发 Enterprise SSO / 多租户 / 复杂 RBAC
不实现 maker-checker / 企业发布委员会
不创建或导入 Enterprise 代码，直到 Personal baseline 稳定
不把 DSH 放进运行时
不要求 Literature RAG 和 Bio Agent 共用一个模型 API
不让任何插件绕过审计链
```

---

## 6. 一句话

```text
个人版的目标不是“缩小版企业平台”，
而是“一个能长期自己维护、自己扩展、自己审计的超级个体工作台”。
```
