# ForgePilot

ForgePilot 是一个自动编码工作流。给它一份需求和一个本地 Git 仓库，它会在新的工作目录中调用编码代理制定计划、修改代码、运行检查并评审结果。评审提出问题后，工作流将意见交给编码代理返工，最多执行三轮。通过评审的文件改动会暂存在新目录的 Git 索引中，供你检查和合入。

## 使用

需要 Python 3.10 或更新版本、Git，以及已配置好的命令行编码代理。代理须能从标准输入接收任务，在当前目录读写代码、运行测试，并把最终回复单独写到标准输出。它的权限由自身配置决定。

在 ForgePilot 根目录运行以下命令。将 `my-coding-agent` 换成实际代理的非交互命令及参数。工作流从源仓库当前提交开始，输出目录须位于源仓库之外且尚未创建。

```sh
python -m app run requirement.md --repo ../my-project --workspace ../my-project-task --agent my-coding-agent
git -C ../my-project-task diff --cached
```

## 单独使用各阶段

以下辅助命令可以单独生成任务说明。输入文件使用 UTF-8 编码。

```sh
python -m app plan requirement.md
python -m app plan requirement.md --prototype page.html
python -m app questions plan.md
python -m app implement requirement.md --plan plan.md
python -m app review requirement.md --plan plan.md --changes changes.diff
```

第一步准备需求说明。如果有静态 HTML 原型，可附上表单字段、选项和表头。需要模型生成计划时，在命令末尾追加 `--model 可执行程序 参数…`，使用支持从标准输入读取任务的模型客户端。将生成并确认的计划存为 `plan.md`，再生成实现建议。评审时提供实际改动的补丁或文本。各阶段由使用者发起，代码变更由使用者应用。

`questions` 从计划的“待确认项”章节提取 Markdown 表格，输出 JSON。表格的四列依次为序号、问题、是否阻塞、建议默认处理。

## 测试

```sh
python -m pip install pytest ruff
python -m pytest
ruff check .
```

## License

ForgePilot is licensed under the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`).
