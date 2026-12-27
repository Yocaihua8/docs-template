---
name: docs-template
description: "创建新项目、从零开发应用/库/脚本、初始化新仓库或明确搭建文档骨架时主动使用，选择最小文档集并检查结果。New project kickoff and documentation scaffolding. 不用于运行现有服务、接管旧项目、修 Bug、只读咨询或单篇文档修改。"
license: MIT
---

# 新项目文档初始化

在用户指定的项目目录中建立能接着开发的文档入口，然后继续用户的原始任务。如果用户只要代码、只读分析或明确关闭文档，跳过初始化。只要预览时全程不写项目，已有项目规范优先。

## 先识别目标

- 用项目入口、版本控制状态和用户要求确定目标根。先让框架脚手架完成它自己的初始化，避免文档妨碍要求空目录的工具。不要在启动服务器、打开工作区或每次迭代时重跑。
- 如果已有 `.docs-template/state.tsv`，按现有索引维护，不再执行初始化器。已有成体系的文档时延续原结构。仅在用户要求补模板时才对这种项目生成到独立临时目录并按差异补缺，保留已有内容和用户改动。
- 从用户描述、项目清单和真实命令中提取事实。未知负责人用 `TBD`，不代签，不读取凭据，不把示例、目标日期或演示命令当实情。

## 按项目选择

单人项目和信息有限的新仓库从 `personal` 的 7 个入口起步。对客户交付选 `commercial`，公开维护的仓库选 `open-source`。可以组合。只为已经确定的需要加包，如 `api`、`data`、`frontend`、`tracking`、`ai-planning`、`tooling`。使用 AI 开发本身不要求建立计划目录。GitHub 协作、CI、许可选择和对外发布都需要明确项目依据。没有真实 GitHub Owner 时不要生成 CODEOWNERS。

## 执行

`skill` 是本文件所在目录，`project` 是目标项目根目录。使用两者的绝对路径，`name` 和 `owner` 取自项目事实。只需 Python 3.8+ 标准库，Windows 可把下方的 `python3` 换成 `py -3`。

```bash
python3 -B -X utf8 "$skill/scripts/init-docs.py" --list-packs
python3 -B -X utf8 "$skill/scripts/init-docs.py" --profile personal --list-values
python3 -B -X utf8 "$skill/scripts/init-docs.py" --target "$project" --project-name "$name" --owner "$owner" --profile personal --dry-run --json
```

1. 按所选组合传入 `--include-pack api,tooling` 等参数。用 `--set 'KEY=VALUE'` 填写已知事实。字段多时用 `--list-values` 输出的格式准备临时 UTF-8 文件，传 `--values-file`。不同文档里的同名字段可用 `路径::KEY=VALUE` 区分。清理本次临时文件。
2. 查看预览中的 `actions`、未替换标记 `unresolved` 与待确认事实 `needs_review`。遇到 `CONFLICT` 查看 `conflicts`，不覆盖、不删状态文件。新项目建设任务已包含文档初始化授权，预览通过后用原参数去掉 `--dry-run` 直接生成。若提示 `Target busy`，等待另一个进程结束后重新检查状态与目录，不删锁。对 `PRESERVE` 文件沿用实际文件名，不将其纳入模板管理。
3. 读回 `docs/README.md`、项目范围和搭建指南。用真实命令和样本验证使用步骤，删除空示例行、虚构记录和未选择的选项，未知项标为 `TBD`，不适用写 `N/A`。不要把所有未知项批量填成已确定的结论。保留可复用模板原文。若 README 已存在且允许编辑，仅补缺失的文档入口，保留其余内容。不要把初始化日期写成发布、授权或验收日期。
4. 对目标根绝对路径分别运行本 Skill 的 `scripts/check-doc-links.py` 和 `scripts/check-placeholders.py`，参数格式为 `python3 -B -X utf8 脚本路径 目标路径`。修复本次产生的问题。区分未填事实、原有问题和检查执行失败。不要为通过检查改写 state、启用严格 CI 或扩大修改范围。
5. 简报文档入口、保留文件、检查结果和仍需用户确认的事实。继续完成用户的原始开发与验证任务。实现后把主要行为和验证结果写入功能索引或对应规格，复核启动说明，重跑双检。
