# docs-template

**为新项目生成中文开发文档。**

用 Codex 起草 README、需求说明和运行指南，也可以用命令行生成 Markdown 模板，自己填写。

[让 Agent 安装](#快速开始) · [示例](examples/order-service/docs/features/order-export.md) · [指南](USAGE.md) · [MIT](LICENSE)

## 生成效果

以[命令行月历](examples/README.md#可执行的字段示例)为例，个人项目默认生成 7 份文档，其中 `features/` 包含功能索引和一份可复用的模板。

```text
README.md          简介
docs/
├─ README.md       导航
├─ requirements/   范围
├─ guides/         运行
├─ features/       功能
└─ style-guide.md  规范
```

| 项目 | 附加模板示例 |
| --- | --- |
| 商业 | [项目报价](docs/business/quotation-estimate.md) · [交付验收](docs/business/delivery-acceptance.md) |
| 开源 | [贡献指南](docs/guides/contributor-guide-template.md) · [行为准则](scaffold/templates/CODE_OF_CONDUCT.md) |

## 快速开始

**复制给 Agent，自动安装 Skill**

```text
请从 GitHub 仓库
Yocaihua8/docs-template
下载最新正式版的
独立 Skill ZIP 包。
按发布页核对 SHA-256，
通过后把 docs-template
装到 Codex 个人技能目录。
不要覆盖已有的同名目录。
验证安装并给出调用示例。
```

也可以[手动下载 ZIP](https://github.com/Yocaihua8/docs-template/releases/download/v2.0.0/docs-template-skill-v2.0.0.zip)，将解压后的 `docs-template` 文件夹放进 `~/.codex/skills/`。

安装后，在项目目录新建 Codex 会话试用。生成文档只需 Python 3.8+ 标准库。

```text
$docs-template
我要做一个命令行月历。
请按个人项目预览文档，
暂时不要写入文件。
```

确认后告诉 Codex「按预览生成」，然后打开 `docs/README.md` 浏览文档。

[命令行试用](USAGE.md#直接试用) · [自动启用](USAGE.md#新建项目时自动使用) · [全部模板](USAGE.md#推荐目录)
