# F-Scientist

本地科研平台使用 Eigenius 记录带类型的命题、实验和证据依赖。科研 Agent 提议下一次实验，discopt-calphad 计算平衡并出具证书，pycalphad 独立复算。内核在图谱提交时调用 SWI-Prolog 检查证明，成功后生成验证轨迹。

## 打开科研工作台

macOS 在仓库根目录执行一次 `bash scripts/install_studio.sh`（需要 Xcode 命令行工具）。双击桌面的 **F-Scientist**，在原笔记本右侧使用科研 Agent。应用由 AppKit 和 WebKit 构建，调用本机项目、Docker 和已登录的 Codex。项目移动到新目录后需要重新安装，旧应用可先移到其他位置。升级同一路径的应用时，安装脚本会把上一版备份到 `.runtime/studio/backups/`。

一本笔记可以记录多轮实验。笔记、讨论和实验记录各自保存，目前没有自动归入同一项目。右侧科研 Agent 用于提问和查看任务进度。打开一条实验后，点“查看实验记录”，中间可切换“计算结果”“研究过程”和“文件与证据”。点“返回笔记本”可继续编辑。网页版在新标签页打开记录。按 **⌘J** 收起或展开 Agent。选中笔记或实验记录中的文字后按 **⌘K** 加入提问草稿，确认后再发送。Agent 不会自动读取整本笔记。编辑过的笔记请在退出前导出或发布。

也可执行 `bash scripts/studio.sh` 使用[浏览器工作台](http://127.0.0.1:18188/)。

- **新建讨论**　输入现象或问题，让 Codex Agent 查资料、比较假设、提出观测方案。从“讨论与实验记录”可打开既有对话。每次回答会带上该课题最近 12 条消息。
- **运行实验**　当前支持固定条件下的镍铝平衡计算。确认后，Agent 根据基准结果选择下一次配比。计算结束后，可查看配比、曲线、报告和原始证据，或直接追问 Agent。
- **复查证据**　重新读取实验文件并运行检查器。通过只说明结果满足指定模型和检查条件，材料性能仍需实测。

工作台仅在本机监听。讨论和实验提案需要联网登录 Codex，会把相关问题、对话和实验数据发给模型。请勿输入未经授权的敏感资料。课题和日志保存在 `.runtime/studio/`，新实验保存在 `runs/`。同时只运行一个任务，关掉网页后任务仍会继续。高级笔记本使用 Docker 服务。

## 前端构建

笔记本和 Agent 面板共用 `platform/shadcn/ui/` 中的六个 [shadcn/ui 官方组件](https://github.com/shadcn-ui/ui/tree/c1ead5c92572ce6e95dc7bb3221feaf2b3aa59a7/apps/v4/registry/new-york-v4/ui)。组件源码、MIT 许可证、样式和 npm 锁文件变更随仓库发布。首次启动需联网安装前端构建依赖。

- `bash scripts/build_studio.sh` 在临时源码目录中构建 Agent 面板，产物写入 `.runtime/studio-ui/`。启动脚本会在缺少产物或源文件更新时自动执行。
- `bash scripts/build.sh && docker compose up -d` 重建并使用带新版笔记本的镜像。已有旧版镜像时需执行一次。升级前请保存正在编辑的笔记并等待计算结束。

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
