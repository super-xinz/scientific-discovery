# Scientific Discovery

输入一个科研问题，让 Codex 提出可检验的假设，由专业求解器执行实验，再用独立验证器检查结论。示例研究 1200 K 下 Ni–Al 合金的 γ/γ′ 两相平衡，保留了第一次目标检查失败、调整成分以及重新计算的证据。

[阅读科研报告](examples/ni-al-1200k/report.md) · [查看实算曲线](examples/ni-al-1200k/curve.png) · [检查数学证明](examples/ni-al-1200k/trial-01/Candidate.lean) · [查阅反向测试](examples/ni-al-1200k/negative-checks/results.json)

## 在本机运行

需要 Git、Docker Compose、Python 3.12、Node.js 22.23 或兼容版本。重新规划实验还需要已登录的 Codex CLI。首次安装会获取固定提交的上游源码、Python 依赖和 Lean 4.36.0，并在缺少镜像时从源码构建 Eigenius。Apple Silicon 支持脚本安装 Lean，其他平台可通过 LEAN 环境变量指定该版本的可执行文件。

~~~bash
git clone https://github.com/super-xinz/scientific-discovery.git
cd scientific-discovery
bash scripts/setup.sh
bash scripts/start.sh
bash scripts/check.sh
~~~

在浏览器打开 [Notebook](http://127.0.0.1:18089/notebooks/)，点 **Open…**，选择 **Scientific Discovery · Ni–Al · ni-al-1200k**，再点 **Run all**。[实际运行截图](examples/ni-al-1200k/notebook.png)。首次启动时，空 Docker 卷载入公开案例的图谱快照。已有科研卷将继续使用其现有数据。检查现有案例无需调用大模型。

重新运行完整科研流程时执行以下命令。新报告写入独立的 runs 子目录。

~~~bash
bash scripts/run_demo.sh "研究 1200 K 下 Ni–Al 相平衡，寻找 γ′ 相分数在 40% 至 60% 之间且接近一半的两相合金。"
~~~

## 一条结论如何接受检查

- [通用科研循环](engine/research_loop.py)将问题、来源、假设、实验、失败原因和修正按依赖关系写入 Eigenius。科研 Agent 通过受限的只读 MCP 接口查询知识并提交实验提案。
- [合金插件](domains/alloy/plugin.py)在固定温压和相集合下调用 discopt-calphad 与 pycalphad。[独立检查器](domains/alloy/verify.py)核对相组成、分数、守恒和证书，Lean 检查杠杆定律及具体候选的数值条件。
- [结论复查](engine/verify_run.py)读取提交时的图谱层，比较文件摘要，重新检查证明。[样例账本](examples/ni-al-1200k/ledger.jsonl)给出每一步的记录标识和对应文件。

本版实测了 Ni–Al 二元插件。热力学证书约束指定模型内的 Gibbs 能量误差，两个含空位的 BCC 模型还要求最低占位率为 0.5。合金计算通过 Python 子进程执行，数学证明由外部 Lean 内核检查。实际合金组织、性能和其他领域插件仍需分别验证。

本项目采用 [AGPL-3.0-only](LICENSE)。[第三方项目、数据来源与许可](docs/third-party.md)
