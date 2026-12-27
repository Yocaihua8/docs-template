# docs-template

**为新项目生成中文开发文档。**

用 Codex 起草 README、需求说明和运行指南，也可以用命令行生成 Markdown 模板，自己填写。

[快速开始](#快速开始) · [示例](examples/order-service/docs/features/order-export.md) · [使用指南](USAGE.md) · [MIT](LICENSE)

## 生成效果

以[命令行月历](examples/README.md#可执行的字段示例)为例，选择「个人项目」会生成 7 份文档。

```text
calendar-demo/
├─ README.md          项目简介
└─ docs/
   ├─ README.md       文档导航
   ├─ requirements/   项目范围
   ├─ guides/         运行指南
   ├─ features/       功能模板
   └─ style-guide.md  写作规范
```

| 项目 | 附加模板示例 |
| --- | --- |
| 商业 | [项目报价](docs/business/quotation-estimate.md) · [交付验收](docs/business/delivery-acceptance.md) |
| 开源 | [贡献指南](docs/guides/contributor-guide-template.md) · [行为准则](scaffold/templates/CODE_OF_CONDUCT.md) |

## 快速开始

生成器只需 Python 3.8+ 标准库。可先预览，已有文件不会被覆盖。

1. [下载 Codex Skill（ZIP）](https://github.com/Yocaihua8/docs-template/releases/download/v2.0.0/docs-template-skill-v2.0.0.zip)，将包里的 `docs-template` 文件夹放进 `~/.codex/skills/`。
2. 在项目目录新建 Codex 会话，输入下面的指令。

```text
$docs-template
我想用 Python 写个命令行月历。
按个人项目预览文档，先不写文件。
```

确认后告诉 Codex「按预览生成」，然后打开 `docs/README.md` 浏览文档。

[命令行试用](USAGE.md#直接试用) · [自动启用](USAGE.md#新建项目时自动使用) · [全部模板](USAGE.md#推荐目录)
