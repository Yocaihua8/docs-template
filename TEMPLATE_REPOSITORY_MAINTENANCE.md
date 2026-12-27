# 模板仓库维护说明

本页描述 `docs-template` 的实现、分发边界和回归入口。下游项目请从实际生成的 `docs/README.md` 开始。

## 1. 模板源文件边界

[分发清单](scaffold/files.tsv) 是下游文件的唯一白名单。[项目起点](scaffold/profiles.tsv) 决定默认包，[能力包](scaffold/packs.tsv) 声明依赖，[字段表](scaffold/placeholders.tsv) 声明必需项和默认值。模板仓库的首页、示例、维护说明、测试、Skill 和维护 CI 不进入下游项目。

| 路径 | 维护边界 |
| --- | --- |
| `docs/BACKLOG.md`、`CHANGELOG.md`、`docs/plans/plan-template.md` | 保留可分发的模板正文。真实维护过程记在提交、PR、工作区外的任务记录或发布说明 |
| `AGENTS.md`、`CONTRIBUTING.md`、`.github/CODEOWNERS`、`.github/pull_request_template.md` | 完整参考版。下游使用 `scaffold/templates/` 的轻量版本 |
| `README.md`、`docs/README.md` | 仓库的查找入口。下游从专用模板生成，自动列出实际文件 |
| `.github/workflows/docs-template-checks.yml` | 维护者的三平台回归。下游显式启用 `github-ci` 后只分发 `scaffold/templates/docs-checks.yml` |
| `SKILL.md`、`agents/openai.yaml` | 项目初始化的触发范围、操作顺序与宿主展示信息。个人 Codex 启动规则由用户单独管理 |

新增文件时检查 source 与 destination、能力包归属、冲突策略、占位符策略、说明和导出字段。同步[使用指南的模板目录](USAGE.md#推荐目录)、[文档地图](docs/README.md)及[迁移映射](template-mapping.md)。[仓库首页](README.md)面向初次使用者，保留项目介绍、示例和使用入口。在空项目和已有文件的项目中验证链接、状态、重复生成和失败恢复。

## 2. 调用与数据流

生成与检查使用 Python 3.8+ 标准库。PowerShell 7 和 Bash 负责兼容已有命令、路径转换与退出码。下游使用生成的 Markdown 无需 Python，执行脚本时才需要解释器。模板版本见 [VERSION](scaffold/VERSION)，状态格式独立使用 schema 1。

| 模块 | 职责 |
| --- | --- |
| `scripts/lib/run-docs.ps1`、`scripts/lib/run-docs.sh` | 每次调用启动一次 Python。Git Bash 只转换路径参数，保留以 `/` 开头的普通字段值 |
| `scripts/lib/manifest.py` | 解析表头和策略，校验路径、重复项和依赖图，固定本次实际使用的素材与字段 |
| `scripts/init-docs.py` | 合并参数和字段，单次替换，生成索引、只读操作清单及状态记录 |
| `scripts/lib/transaction.py` | 预检、暂存、无覆盖发布、落盘核对和失败清理。安装器复用同一写入流程 |
| `scripts/lib/doclib.py` | 统一路径、扫描范围、占位符语法和摘要计算。旧 `Get-TemplateTextHash` 与 `template_text_hash` 仍可调用 |
| `scripts/check-doc-links.py` | 离线解析本地引用，每次调用按文件、路径和目录缓存结果。模板仓库依据分发目的地解析专用入口 |
| `scripts/check-placeholders.py` | 核对活动文档和复用模板，支持 Consumer 及 TemplateRepository 两种模式 |
| `scripts/check-docs-consistency.py` | 仅检查脚本所属仓库，拒绝额外路径。核对 `docs/` 下每份 Markdown 在使用指南与迁移映射中的引用，以及文档地图 § 2 的目录条目 |
| `scripts/package-skill.py` | 打包白名单模板、启动脚本、Skill 元数据和许可证，安装后按源文件逐字节核对 |

### 选择与填写

`core` 始终启用。先从各起点移除允许排除的默认包，再加入显式选择和传递依赖。遇到循环依赖、未知名称或仍有依赖的排除项立即报错。列表和生成共用同一选择过程。

字段发现只读取本次渲染正文，默认截去指定的填写示例附录。未声明默认值的正文标记会进入导出表。`路径::字段` 先于全局值，同一作用域命令行覆盖字段文件。保留的用户文件不计入替换范围。`--require-complete` 拒绝残留标记，`needs_review` 另列实际填入 `TBD` 的字段。项目事实、可运行性、许可和验收日期仍需核实。

### 写入与恢复

1. 逐段检查已存在的源和目标路径。拒绝链接、junction、其他重解析点、文件系统根、模板仓库和它的上下级目录。所有目标完成预检后才允许写入。
2. 按目录缓存实际文件名。标记为 `preserve` 的根目录 Markdown 可以保留唯一的大小写变体，索引和预览沿用原名。其余大小写冲突会阻断整批写入，避免本地生成后在其他平台出现断链。
3. 仅 `CREATE` 可写。已有同内容的文件保持原样。`PRESERVE` 保留差异并排除在状态表外。`CONFLICT` 或严格模式不满足时不写目标。
4. 写入到回滚结束期间，其他初始化器不能同时发布到同一目录。Windows 独占创建退出即删除的 `.docs-init.lock`，POSIX 对目标目录使用非阻塞 `flock`。预览和无需写入的重复执行不加锁。
5. 新文件在目标同目录独占创建临时文件。Windows 使用不替换已有文件的重命名，POSIX 通过硬链接发布，文件系统不支持时返回读写错误。复核全部结果，再发布状态文件或 Skill 的入口文件。
6. 可捕获的写入失败按逆序回滚。删除前同时复核文件身份和内容，仅移除本次创建的空目录。保留并报告后来被编辑、替换或新增内容的路径。没有递归清空项目的分支。

每个文件单独发布。断电、强制结束进程以及其他写入者在检查与文件操作之间替换目录，均超出整批回滚的保证。中断后先用相同模板、参数和日期预览，核对已有文件和遗留的 `.docs-init-*`。若有冲突，在空目录生成并按差异合并。不要覆盖已编辑文档或重造状态来消除报错。

### 检查范围

- `.docs-template/state.tsv` 有七列，包含 schema 版本、模板版本、目标路径、源路径、包、占位符策略及 SHA-256。检查器验证格式、路径、版本一致性与重复记录。仅对 `preserve-template` 复验文件内容，允许活动文档正常编辑。
- 可复用模板只允许 `docs/style-guide.md` 与 `*-template.md`。按 LF 归一化摘要，保留 BOM、末行换行和其他字节差异。兼容旧版原始字节和 CRLF 摘要。完全没有元数据目录的旧项目沿用文件名规则。已有目录却缺少状态文件会报错。
- Git 工作区用 `git ls-files -z` 选取已跟踪和未忽略的新文件。无 Git 时跳过常见依赖、构建和缓存目录。显式指定的单个文档始终检查。占位符检查的相对目标从脚本所属项目解析，链接检查的相对目标从当前目录解析。检查其他项目时统一传绝对路径。
- 链接检查覆盖常用单行 Markdown 链接、图片、引用定义、标题、显式 HTML 锚点及大小写。忽略代码、注释和外部 URL。复杂嵌套、跨行语法、站点插件生成的锚点和自定义渲染规则需在实际发布环境核对。
- `github-ci` 会检查链接和占位符。缺失链接或检查执行错误始终阻断。创建 `.docs-template/strict-ci` 前，活动文档的残留标记只提示。启用后同样阻断。

## 3. 验证

从仓库根运行。完整回归需要 Git、PowerShell 7、Bash 和 Python。Windows 优先使用 Git for Windows 的 Bash，macOS 与 Linux 可将 `py -3` 换成 `python3`。临时目录需在仓库外，避免触发初始化器的目标保护。

```powershell
py -3 -B -X utf8 -m unittest discover -s scripts/tests -v
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/test-docs-template-checks.ps1
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/test-init-docs.ps1
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/test-doc-links.ps1
pwsh -NoProfile -File scripts/check-docs-consistency.ps1
pwsh -NoProfile -File scripts/check-placeholders.ps1 -Mode TemplateRepository
pwsh -NoProfile -File scripts/check-doc-links.ps1 .
git diff --check
```

```bash
bash scripts/check-docs-consistency.sh
bash scripts/check-placeholders.sh --mode template
bash scripts/check-doc-links.sh .
python3 -B -X utf8 scripts/tests/benchmark.py --runs 5
```

属性回归覆盖项目组合、依赖闭包、实际字段表、模板摘要、写入失败与并发改动、路径边界、重复标题、生成后的 CI 行为和压缩包独立运行。性能命令按任务输出 JSON，给出每轮端到端秒数与中位数。可重复传入 `--runner bash`、`--runner powershell` 或 `--runner python`。比较版本时核对环境、输入和实际生成数量。

维护 Skill 时先在独立技能父目录试装，运行 `--check`、离线生成和下游双检。打包及个人安装命令见[使用指南](USAGE.md#安装-codex-skill)。不要把本仓库 CI、测试目录、示例数据或个人配置加入安装包。
