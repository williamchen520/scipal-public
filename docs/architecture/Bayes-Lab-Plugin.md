# BO Lab 插件（W1）

> 日期：2026-11-17  
> 状态：插件代码完成，默认关闭  
> 目的：可选离线 GP-UCB 参数实验，不接基座

---

## 1. 定位

```text
独立插件
默认 enabled=false
不参与线上检索
不自动改参数
```

只做：

```text
创建 study
observe(point, value)
suggest()
```

---

## 2. API

```text
GET  /api/bayes-lab/health
POST /api/bayes-lab/studies
POST /api/bayes-lab/studies/<id>/observe
POST /api/bayes-lab/studies/<id>/suggest
```

创建：

```json
{"bounds": [[0, 1], [0, 0.2]], "kappa": 2.0}
```

观测：

```json
{"point": [0.1, 0.05], "value": 0.62}
```

---

## 3. 算法

```text
GP + RBF kernel + UCB
初始点随机
候选池随机采样
无观测时返回随机点
```

依赖：

```text
numpy
flask
```

不依赖 core 内部模块。

---

## 4. 审计

```text
logs/bayes-lab.jsonl
SCIPAL_BAYES_AUDIT_PATH
```

记录：

```text
create / observe / suggest
study_id
point / value / bounds
timestamp
```

不记录检索 query/回答。

---

## 5. 启用

```text
SCIPAL_PLUGINS=data_sandbox,bayes_lab
```

默认不启用。

---

## 6. 未做

```text
没有接 trace/Lab 评测
没有真实参数实验
没有自动上线
没有多目标约束
```

---

## 7. 启动条件

```text
dev >= 100
held_out >= 30
锁定 2–3 个连续参数
baseline parity 通过
```

未满足：

```text
不跑真实 BO
```

---

## 8. 一句话

```text
BO 插件是工具，不是主链路
数据不够时，启用它只会得到过度拟合的“最优参数”
```
