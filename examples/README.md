# 精简填写示例

本目录展示**一份活动文档填好后是什么样子**。这里用虚构项目给出内容深度和写作口径示范，不代表任何 profile 的完整生成结果。

## 可执行的字段示例

从仓库根运行以下命令，在同级目录生成一份可实际试用的月历项目说明。字段取自 [personal.values](personal.values)，包含同名字段按文件赋值的示范。

```bash
bash scripts/init-docs.sh --target ../calendar-demo --profile personal --project-name 月历 --owner 示例作者 --values-file examples/personal.values --require-complete
```

运行 `python -m calendar 2024 2`，最后一行应能看到 29 日在星期四列。Windows 可将 `python` 换成 `py -3`。

## 当前示例

| 目录 | 主题 | 覆盖文档 |
| ------ | ------ | ---------- |
| `order-service/` | 订单中心后台（虚构） | 需求背景、功能规格（订单导出）、ADR 决策、BACKLOG 台账 |

## 使用方式

1. 浏览 `order-service/` 中的文档，理解各字段"应该填成什么样"以及“需求 → 功能 → ADR → BACKLOG”如何互相联动
2. 使用根目录初始化器生成适合项目的 profile / pack，再按相同口径填写
3. 将实际项目参数保存在自己的文件里。示例目录不参与下游分发

## 扩展说明

示例刻意保持**最小可读**：仅填写需求背景、1 份功能文档、1 份 ADR 和 1 份 BACKLOG，演示“现状文档 + 决策记录 + 待办台账”的分工。若要查看 personal、commercial、open-source 三类项目实际会生成哪些文件，请在仓库根目录运行初始化器的 dry-run；最终文件集合以 `scaffold/` manifest 为准。
