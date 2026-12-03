# F-Scientist

本地科研平台使用 Eigenius 记录带类型的命题、实验和证据依赖。科研 Agent 提议下一次实验，discopt-calphad 计算平衡并出具证书，pycalphad 独立复算。内核在图谱提交时调用 SWI-Prolog 检查证明，成功后生成验证轨迹。

## 打开科研工作台

在仓库根目录运行 `bash scripts/studio.sh`，打开 [F-Scientist](http://127.0.0.1:18188/)。macOS 可先运行一次 `bash scripts/install_studio.sh`，以后双击桌面的 F-Scientist 即可用 Chrome 打开。桌面应用依赖当前仓库路径，移动仓库后需重新生成。

- **新建课题**　输入现象或问题，让 Codex Agent 查资料、比较假设、提出观测方案。左侧可重新打开课题继续问。每次回答会带上该课题最近 12 条消息。
- **运行实验**　当前支持固定条件下的镍铝平衡计算。确认后，Agent 根据基准结果选择下一次配比。计算结束后，可查看配比、曲线、报告和原始证据，或直接追问 Agent。
- **复查证据**　重新读取实验文件并运行检查器。通过只说明结果满足指定模型和检查条件，材料性能仍需实测。

工作台仅在本机监听。讨论和实验提案需要联网登录 Codex，会把相关问题、对话和实验数据发给模型。请勿输入未经授权的敏感资料。课题和日志保存在 `.runtime/studio/`，新实验保存在 `runs/`。同时只运行一个任务，关掉网页后任务仍会继续。高级笔记本使用 Docker 服务。

## 命令行运行

需要 Docker Compose、Git、Python 3.12、Node.js 22.23 或兼容版本，以及已登录的 Codex CLI。

```sh
bash scripts/run_demo.sh
```

脚本从公开的 22 at.% Al 基准开始计算。首次运行获取固定提交的源码、安装 Python 环境并构建服务。每次研究写入独立的 `runs/r…` 目录，包含原始求解结果、报告、曲线、Notebook、证明和回执。默认 Notebook 服务位于 http://127.0.0.1:18189 。

```sh
bash scripts/build.sh --no-cache
bash scripts/setup.sh
bash scripts/restore.sh
```

复查命令将发行快照恢复至新的 Docker 卷，按历史图层读取目标与证据并重新提交证明。可用 `COMPOSE_PROJECT_NAME` 指定未使用的项目名。

## 独立复现和本轮结果

`bash scripts/reproduce.sh` 每次创建独立的 Compose 项目、数据卷和本地端口，完成求解、证明检查及 Notebook 发布。命令会打印服务地址和报告路径。已有发行镜像可直接使用，完全重编译可先执行 `bash scripts/build.sh --no-cache`。

[科研报告](examples/ni-al-1200k/report.md) · [原生 Notebook](examples/ni-al-1200k/notebook.json) · [逐项验收与命令](acceptance/README.md) · [证明能力迁移对照](docs/proof-migration.md)
