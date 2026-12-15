# B4 仪器电脑数据接入预研

> 日期：2026-12-15  
> 状态：pre-research（无仪器电脑、无真实数据）  
> 结论：暂停 B4 实施，不进入实现门禁  
> 关联：`00-execution-plan.md`

## 1. 触发原因

当前没有：

```text
可安装 SiteRunner 的仪器电脑
真实的流式细胞仪/其他设备导出数据
仪器厂商接口、账号或网络策略
真实样本的 FCS / CSV / TSV 文件
```

因此 B4 不是“待开发的代码任务”，而是“等待硬件与数据条件的预研任务”。

## 2. 预研目标

在不接触真实生产数据的前提下，先把接入边界研究清楚：

```text
仪器电脑能否安装 outbound-only SiteRunner
共享目录 / Watch folder / 离线介质 / 厂商 API 哪条路径可行
FCS / CSV / TSV 数据的元数据、panel、通道和导出形态
仪器网络策略、账号、权限、磁盘和运行环境
原始数据不出站时，哪些 QC/图表/摘要可以回传
样本数据的授权、脱敏、留存和数据分级
```

## 3. 需要采集的输入

```text
仪器型号和厂商
操作系统 / CPU / 内存 / 磁盘
是否允许安装本地进程或容器
是否允许出站 HTTPS
是否可访问只读共享目录
导出的文件格式和样例行数
仪器软件版本与厂商 API/SDK 文档
操作员工作流与人工审批点
```

## 4. 研究问题

```text
1. 本地 SiteRunner 是否能安装？是否需要管理员权限？
2. 能否只读访问原始数据目录？是否支持文件锁/增量文件？
3. 仪器是否有导出完成通知，还是需要 watch folder？
4. FCS 文件是否需要解析 panel/channel/spillover？
5. 本机数据是否允许留存 scratch？谁清理？保留多久？
6. 哪些结果可以上传？QC、artifact、图表、报告是否允许？
7. 离线无网络时是否需要签名清单/介质导入？
8. 如何避免 DSH 直接 SSH 仪器、避免任意 shell？
```

## 5. 预研产出

```text
B4 仪器接入调研记录
数据格式样本（脱敏/合成）
SiteRunner 可行性结论
网络和权限安全评审
数据分级/留存/上传策略
是否进入 B4 实现的门禁决策
```

## 6. 进入 B4 实现的条件

至少满足：

```text
有一台可用的仪器电脑
有一份真实的、可授权使用的样本导出数据
明确 SiteRunner 安装/只读数据访问路径
明确 raw 数据不出站和 artifact 回传策略
通过安全/权限评审
```

不满足时：

```text
不写 instrument runner
不接真实仪器
不把 B4 标成 done
不声称已支持流式数据
```

## 7. 当前状态

```text
B4 implementation: not started
B4 pre-research: active
blocked_by: instrument computer + real data
next implementation phase: B5
```
