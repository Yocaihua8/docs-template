# docs-template 使用指南

[项目介绍](README.md) · [Codex 安装与自动使用](#安装-codex-skill) · [命令行试用](#直接试用) · [选择文档](#选择文档) · [参数速查](#参数速查) · [检查与恢复](#检查与恢复) · [模板目录](#推荐目录)

使用 Codex 可以直接安装独立 Skill。手动生成文档时，请下载或克隆本仓库，在仓库根目录执行下方命令。

## 直接试用

使用 Python 3.8+ 标准库，无需安装 Python 包。下面两种入口任选一种，从本仓库根目录运行。示例使用 [月历字段文件](examples/personal.values)，目标为仓库同级的 `calendar-demo`，父目录需已存在。

### PowerShell 7

```powershell
$options = @{
  Target = "../calendar-demo"
  ProjectName = "月历"
  Owner = "示例作者"
  Profile = "personal"
  ValuesFile = "examples/personal.values"
  RequireComplete = $true
}
./scripts/init-docs.ps1 @options -DryRun
```

看过计划后，执行 `./scripts/init-docs.ps1 @options` 写入。Windows 可以用 `py -3 --version` 检查 Python。

### Bash

```bash
options=(--target ../calendar-demo --project-name 月历 --owner 示例作者
         --profile personal --values-file examples/personal.values --require-complete)
bash scripts/init-docs.sh "${options[@]}" --dry-run
```

执行 `bash scripts/init-docs.sh "${options[@]}"` 写入。也可以用 `python3 -B -X utf8 scripts/init-docs.py` 加同样的长参数。

### 换成自己的项目

把目标、项目名和负责人换成真实值。先生成空白字段表，按注释填入已知信息，然后运行预览。下面命令会在当前目录写入 `fields.txt`，已有同名文件时请换名。

```bash
bash scripts/init-docs.sh --profile personal --list-values > fields.txt
bash scripts/init-docs.sh --target ../my-project --project-name my-project \
  --owner alice --profile personal --values-file fields.txt --dry-run --json
```

也可以省略字段文件和严格检查，直接生成草稿。活动文档默认去掉末尾的填写示例。填写项目背景、验证实际命令，再按 [功能说明](docs/features/README.md) 从模板创建功能文档。可参考[订单中心样例](examples/README.md)。

## 安装 Codex Skill

[docs-template Skill](SKILL.md) 内含生成器、检查工具和模板。安装包和源码两种方式任选一种。

### 解压独立安装包

1. 到 [Releases](https://github.com/Yocaihua8/docs-template/releases/latest) 下载文件名以 `docs-template-skill-` 开头的 ZIP 附件。运行脚本需要 Python 3.8 或更高版本，无需安装第三方包。
2. 将压缩包中的 `docs-template` 文件夹放进 `~/.codex/skills/`。Windows 对应 `%USERPROFILE%\.codex\skills\`。设置了 `CODEX_HOME` 时，使用其下的 `skills/`。已有同名目录时先在其他目录解压并比较差异，保留本地改动。
3. 确认文件位于 `~/.codex/skills/docs-template/SKILL.md`。打开 Codex 新会话，输入“用 `$docs-template` 为当前新项目预览文档，暂时不写文件”。

### 从源码安装

如果已经克隆本仓库，在仓库根目录运行以下命令即可安装并核对内容。

```powershell
py -3 -B -X utf8 scripts/package-skill.py --install
py -3 -B -X utf8 scripts/package-skill.py --check
```

macOS 和 Linux 使用 `python3`。默认安装到 `$CODEX_HOME/skills/docs-template`，未设置时使用 `~/.codex/skills/docs-template`。可用 `--skills-dir` 指向已存在的技能父目录，或用 `--zip ../docs-template.zip` 生成独立包。安装器遇到有差异的旧安装会停止。更新前可在空白技能目录试装并比较差异。

## 新建项目时自动使用

Skill 声明允许隐式调用。若希望新会话在建项目时主动加载，可把下面的规则放入个人 Codex 的 `AGENTS.md`。安装命令本身不会改个人指令。

> 从零创建项目、初始化新仓库或明确要求搭建文档骨架时，自动使用 `$docs-template`。先完成框架初始化，保留已有内容。已有完整文档或状态文件时沿用现状。日常启动服务、打开项目、修复或接管旧项目时不重新生成。遵守用户仅要代码、预览或关闭文档初始化的要求。

新会话中可以直接说“帮我从零建一个处理 CSV 的本地工具”。也可以显式使用 `$docs-template`。触发由 Codex 读取任务和指令后决定，没有登录脚本、文件监控或 Git 钩子。

## 选择文档

| 起点 | 默认内容 | 适用项目 |
| ------ | ---------- | ---------- |
| `personal` | `core`，含两个 README、背景与范围、搭建指南、功能索引、功能模板和写作规范 | 单人项目、工具、原型 |
| `commercial` | 核心、需求、跟踪、报价、客户确认、交付验收、安全和本地检查 | 面向客户交付 |
| `open-source` | 核心、跟踪、贡献、安全、治理、支持、许可证决策和本地检查 | 准备公开维护的项目 |

可以组合起点。所有默认起点都不会自动安装托管平台 CI。开源起点不会伪造 `LICENSE`，项目许可证需另行确认。模板仓库自身采用 [MIT License](LICENSE)。

常见组合包括个人工具加 `tracking,tooling`，前后端联调加 `frontend-api-contract`，客户交付加 `team,release-support`。依赖自动补齐，例如前后端契约会引入 `frontend`、`api` 和 `architecture`。不可排除 `core`、显式加入的包或仍被依赖的包。

### 参数速查

| PowerShell | Bash / Python | 作用 |
| ------------ | --------------- | ------ |
| `-Target`、`-ProjectName`、`-Owner` | `--target`、`--project-name`、`--owner` | 生成时必填。目标可为已有项目目录，不能选文件系统根、模板仓库或其上下级 |
| `-Date` | `--date` | `YYYY-MM-DD`，默认本地当天，仅作更新日期。固定日期便于复现 |
| `-Profile` | `--profile` | 至少一个起点，多项可用逗号分隔 |
| `-IncludePack`、`-ExcludePack` | `--include-pack`、`--exclude-pack` | 增减能力包，见[完整依赖表](scaffold/packs.tsv) |
| `-ListProfiles`、`-ListPacks` | `--list-profiles`、`--list-packs` | 查看当前可选项 |
| `-ListPlaceholders` | `--list-placeholders` | 按组合列出真实元数据与正文字段。以上三个列表可加 `-Tsv` 或 `--tsv` |
| `-ListValues`、`-ValuesFile` | `--list-values`、`--values-file` | 导出或读取 UTF-8 字段文件，配置与生成时的起点、能力包保持一致 |
| `-SetValue` | `--set` | 单行 `KEY=VALUE`。PowerShell 可传数组，Bash 可重复传入 |
| `-DryRun`、`-Json` | `--dry-run`、`--json` | 只读预览、输出结构化计划。两个开关独立使用 |
| `-RequireComplete` | `--require-complete` | 若活动文档仍有占位符，阻止整次生成 |
| `-KeepExamples` | `--keep-examples` | 保留活动文档末尾“附录：填写示例”。可复用模板始终原样保留 |

字段文件每行一项，忽略空行、以 `#` 开头的注释及留空值。值中的 `=` 会保留。`docs/guides/setup.md::DESCRIPTION=启动条件` 只作用于该文件。文件专用值优先于全局值，同一作用域内命令行优先。不要填入凭据。项目名、负责人和日期使用专用参数。

`--json` 在预检结束后输出 `actions`、`counts`、`conflicts`、`unresolved`、`needs_review` 和 `exit_code` 等字段。`conflicts` 按路径说明冲突原因，`unresolved` 记录未替换标记，`needs_review` 列出填成 `TBD` 的字段。严格检查不会证明事实属实。`N/A` 表示明确不适用。参数、路径、清单和执行错误由标准错误与进程退出码报告。

## 检查与恢复

**先读预览里的动作。** `CREATE` 新建，`UNCHANGED` 逐字节相同，`PRESERVE` 保留原入口并提示人工合并，`CONFLICT` 阻止整次写入。已有 README 被保留时，请自行补上 `[项目文档](docs/README.md)` 入口。

已有 `readme.md` 等允许保留的根目录 Markdown 时，索引沿用实际文件名。目录大小写不同（如 `Docs/` 对应 `docs/`）、同一名称有多种拼法或其他目标大小写冲突时，生成会停止。可在空目录生成后手动合并，不要直接改名或删除原文件。

同一目标同时只允许一个初始化命令写入。遇到 `Target busy` 时，等另一个进程结束后重新预览。Windows 写入时会临时创建 `.docs-init.lock`，进程退出后系统会自动清理。不要手动删除锁文件。

相同输入、日期和模板版本可以重复执行。项目已经改写文档、准备增减能力包或更新模板版本时，在新目录生成后按差异合并。保留 `.docs-template/state.tsv`，避免直接删除状态或覆盖用户内容。中途报错会尝试撤销本次创建且内容未变的文件，`RETAINED` 表示保留待核对的路径。

| 命令 | 退出码 |
| ------ | -------- |
| 初始化 | `0` 成功或预览通过，`2` 参数或路径，`3` 冲突，`4` 模板或清单，`5` 读写，`6` 仍有未填标记 |
| 检查 | `0` 通过，`1` 内容问题，`2` 目标、状态或检查执行错误 |

加入 `tooling` 后，在**目标项目根目录**运行以下命令。Bash 入口分别为 `bash scripts/check-doc-links.sh`、`bash scripts/check-placeholders.sh`。未分发工具时也可从模板仓库调用这两项命令，传入目标项目绝对路径。

```powershell
pwsh -NoProfile -File scripts/check-doc-links.ps1
pwsh -NoProfile -File scripts/check-placeholders.ps1
```

链接检查覆盖本地文件、图片、路径大小写、常用 Markdown 标题与片段，忽略外部网址。Git 项目检查已跟踪文件和未忽略的新文件。显式指定的文件单独检查。占位符检查按状态表区分活动文档与可复用模板，复制模板时请编辑新文件。

### GitHub 协作

`github` 生成 PR 模板、Issue Forms 与 CODEOWNERS。`github-ci` 还会加入本地检查工具和 [Actions 工作流](scaffold/templates/docs-checks.yml)。两者都需要真实的 `GITHUB_OWNER`，例如 `-SetValue 'GITHUB_OWNER=@org/team'` 或 `--set 'GITHUB_OWNER=@org/team'`。替换成实际用户或团队，联系方式确认后再配置 Issue 链接。

失效链接、损坏的模板状态和执行错误立即阻断构建。活动文档里的残留字段起初只提示。确认本地检查通过后，创建并提交空文件 `.docs-template/strict-ci` 开启严格检查。

## 推荐目录

下表供查找模板。目标项目的实际文件以生成后的 `docs/README.md` 和 [分发清单](scaffold/files.tsv) 为准。已有文档的项目可以先查[迁移映射](template-mapping.md)。

| 任务 | 入口 |
| ------ | ------ |
| 入门 | [文档地图](docs/README.md) · [范围](docs/requirements/project-background-and-scope.md) · [搭建](docs/guides/setup.md) · [写作规范](docs/style-guide.md) |
| 功能与需求 | [功能索引](docs/features/README.md) · [功能模板](docs/features/feature-template.md) · [模块](docs/requirements/functional-modules.md) · [用例](docs/requirements/use-cases.md) · [范围冻结](docs/requirements/mvp-scope-freeze.md) |
| 设计决策 | [系统设计](docs/design/system-design-overview.md) · [架构](docs/design/architecture-overview.md) · [风险](docs/design/risk-register.md) · [RFC](docs/design/rfc-template.md) · [ADR 索引](docs/adr/README.md) · [ADR 模板](docs/adr/ADR-000-template.md) |
| 接口与数据 | [API](docs/design/api-spec.md) · [兼容性](docs/design/api-changes.md) · [接入](docs/guides/integration-guide-template.md) · [数据库](docs/design/database-design.md) · [权限](docs/design/permission-matrix.md) · [状态验收](docs/design/state-flow-and-acceptance.md) |
| 前端 | [线框图](docs/design/ui-wireframes.md) · [页面](docs/design/page-module-contract.md) · [组件](docs/design/component-api-contract.md) · [联调](docs/design/frontend-backend-contract-check.md) |
| 跟踪与计划 | [待办](docs/BACKLOG.md) · [开发日志](docs/devlog/README.md) · [日志模板](docs/devlog/devlog-template.md) · [计划](docs/plans/README.md) · [计划模板](docs/plans/plan-template.md) |
| 交付 | [报价](docs/business/quotation-estimate.md) · [客户确认](docs/business/customer-confirmation.md) · [变更](docs/business/change-request-template.md) · [验收](docs/business/delivery-acceptance.md) · [支持](docs/guides/support-policy.md) |
| 协作 | [团队](docs/guides/team-collaboration.md) · [分支](docs/guides/branch-conventions.md) · [冲突](docs/guides/merge-conflict-playbook.md) · [入职](docs/guides/onboarding.md) · [术语](docs/glossary.md) |
| 开源 | [贡献者](docs/guides/contributor-guide-template.md) · [许可证选择](docs/guides/license-selection.md) · [治理](docs/guides/open-source-governance.md) · [安全](docs/guides/security.md) |
| 发布与迁移 | [测试](docs/guides/testing.md) · [发布](docs/guides/release-process.md) · [版本迁移](docs/guides/migration-guide-template.md) · [技术迁移](docs/guides/technical-migration-plan.md) |
| 运行 | [值班](docs/guides/runbook.md) · [排障](docs/guides/troubleshooting.md) · [失误预防](docs/guides/project-failure-patterns-and-prevention.md) · [复盘](docs/devlog/postmortem-template.md) |

维护本仓库时，请按[维护说明](TEMPLATE_REPOSITORY_MAINTENANCE.md)运行回归和打包检查。不要把真实维护记录填入分发模板。
