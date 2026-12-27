# docs-template

**一套中文项目文档模板，帮你和团队写清楚项目要做什么、怎么运行、怎样验收。**

告诉 Codex 你的项目想法，它会根据已知信息起草 README、运行指南和功能说明。你也可以用命令行生成模板，自己填写。

个人项目默认生成 7 份文档，从项目里的 `docs/README.md` 就能找到它们。给客户交付时可以加上报价和验收单，做开源项目时可以加上贡献指南。

## 写出来是什么样？

拿示例项目里的「订单导出」来说，接手的人可以直接查到这些约定。

- [要导出哪些数据？](examples/order-service/docs/requirements/project-background-and-scope.md) 这一版只导出订单，不含商品明细。
- [超过 5 万行怎么办？](examples/order-service/docs/features/order-export.md) 提示用户缩小筛选范围，分批导出。
- [为什么用对象存储？](examples/order-service/docs/adr/ADR-005-export-storage-choice.md) 即使导出和下载由不同的服务器处理，它们也能访问同一份文件。

## 怎么开始？

[下载 Codex Skill](https://github.com/Yocaihua8/docs-template/releases/latest)，把解压后的 `docs-template` 文件夹放进 `~/.codex/skills/`。在 Codex 新会话中试试下面的请求。

> 用 `$docs-template` 给我的订单管理工具准备文档。第一版只做订单查询和 CSV 导出，先让我看看会生成哪些文件。

生成文档需要 Python 3.8 或更高版本，无需安装第三方包。已有文档会保留，遇到冲突会先停下来。

[命令行试用](USAGE.md#直接试用) · [新项目自动使用](USAGE.md#新建项目时自动使用) · [全部模板](USAGE.md#推荐目录) · [MIT 许可证](LICENSE)
