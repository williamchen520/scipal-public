# SciPal SDD 一页说明

> 给第一次接触这个项目的人。读完大约 3 分钟。

## 这是什么

SciPal 用一套“先写清什么算完成，再让机器检查，最后人工批准”的流程改代码。

一句话：

```text
不是让 AI 自动写更多代码，
而是让 AI 改完后，能证明它没有绕过人类批准的规则。
```

## 它解决什么问题

普通测试只能证明“代码能跑”。
它不能证明：

```text
路由没重复
输入输出路径没被改
数据没有被误删
权限没有被绕过
生成物不是旧版本的
```

SDD 把这些变成可执行的检查。

## 它不解决什么

```text
不验证生物学结论
不替代 code review
不自动合并
不保证 AI 不会犯错
```

## 三分钟流程

```text
1. 只改一个主题
2. 写清完成标准
3. 改代码
4. 跑检查
5. 开 PR，等人批准
```

## 最常用的五条命令

```bash
python scripts/validate_arch.py
python scripts/export_routes.py --check
python scripts/export_code_map.py --check
python scripts/export_code_graph.py --check
python scripts/check_spec_trace.py
```

改完后如果这些命令报 stale：

```bash
python scripts/export_routes.py --write
python scripts/export_code_map.py --write
python scripts/export_code_graph.py --write
```

## 什么时候必须停下来问人

```text
要改 ARCHITECTURE.json
要删/改生产数据
要改 schema 或 migration
要改权限 / 租户隔离
要重建向量索引
任何不可回滚的操作
```

不要只回复“批准”。
要说清楚具体对象：

```text
确认删除 scipal_bench
确认执行不可回滚 migration
```

## 下一步

```text
我要改代码      -> CHECKLIST.md
我要改高风险项  -> CHANGE-RISK-PLAN.md
我是 AI/维护者  -> SDD-DEVELOPMENT.md
我要看全部规则  -> ../.dsh_rules
```
