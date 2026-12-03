# 发行验收

**从头计算通过。** 2026-12-03 在独立 Git 检出中，使用新编译的内核与编排器、空卷和新的 Codex 科研会话，计算基准和候选点。运行源码提交为 `0c6e54c2278db670600c1b08a8c1792c53098e86`。发行提交另包含本轮证据和启动脚本。[启动与运行日志](compute.log) · [运行后重验](compute-replay.json)

**从快照复查通过。** 停止第一次运行的内核后导出 RocksDB，用另一个空卷恢复。复查从历史图层取回命题、证明载荷和验证轨迹，核对实验文件、政策和依赖后再次申请证明检查。Notebook 的图表查询在恢复卷上返回 22 个数值，结论查询返回本轮的记录。[恢复日志](restored.log) · [Notebook 查询输出](notebook-queries.json)

| 验收项 | 可复现的入口 | 本轮证据 |
|---|---|---|
| 固定上游并重新编译 | `bash scripts/build.sh --no-cache` | [固定提交与树哈希](../scripts/fetch-upstream.sh)、[冷构建](build/build.log)、[最终内核](build/final-kernel.log)、[完整编排器](build/final-orchestrator.log) |
| 检查实际镜像和注册机构 | `python3 -m scripts.audit_images runs/image-audit`；`docker compose exec kernel eigenius --endpoint http://localhost:50051 list-institutions` | [发行镜像 ID、归档成员数与解释器版本](images/images.json)、[系统包与 Rust 依赖树](images/)、[机构清单](images/institutions.txt) |
| 基线差异与新证书语言 | `python -m scripts.proof_smoke runs/proof-smoke`，Python 使用安装环境 | [旧机构正反例](legacy/)、[新机构 15 个原始结果](native/)、[能力及设计边界](../docs/proof-migration.md) |
| 错绑命题、个体、前提，耗尽预算及不支持的类型 | 同上，逐个断言新命题没有验证轨迹 | [错绑](native/wrong-target.json)、[无见证前提](native/forged-premise.json)、[缺证据](native/missing-evidence.json)、[预算](native/exhausted.json)、[超出片段](native/unsupported.json) |
| 一般杠杆定律和精确数值 | `bash scripts/check.sh` | [分开的命题和证明](../examples/ni-al-1200k/trial-01/proof.json)、[签发的轨迹](../examples/ni-al-1200k/trial-01/receipts.json)、[大整数及边界用例](../tests/test_prolog.py) |
| 从基准失败到修正 | `bash scripts/reproduce.sh` | [基准失败原因](../examples/ni-al-1200k/baseline/verification.json)、[实际提示](../examples/ni-al-1200k/trial-01/prompt.txt)、[Agent 查询](../examples/ni-al-1200k/trial-01/planner-tools.json)、[自主提案](../examples/ni-al-1200k/trial-01/proposal.json)、[全过程图谱回执](../examples/ni-al-1200k/ledger.jsonl) |
| 两套求解与完整竞争相 | 同上 | [逐相原始上下界与占位率条件](../examples/ni-al-1200k/trial-01/certificate.json)、[成分、分数与版本](../examples/ni-al-1200k/trial-01/result.json)、[扫描数据](../examples/ni-al-1200k/curve.csv) |
| 逆置公式、区间内篡改分数、删除基准或候选、缺相和搜索未完成、修改证明与政策 | `python -m scripts.negative_checks examples/ni-al-1200k`（重新生成此目录的反向测试记录时可先复制到 runs） | [9 个拒绝结果](../examples/ni-al-1200k/negative-checks/results.json)、[限时求解的原始证书](../examples/ni-al-1200k/negative-checks/budget-limited-certificate.json) |
| 修改部署的规则后重放 | `bash scripts/test_rule_replay.sh` | [拒绝结果](changed-rules.json)、[规则变化前后的运行记录](changed-rules.log) |
| 恢复发行快照 | `bash scripts/restore.sh`，默认使用端口 18190；仅可恢复到空卷 | [快照](../examples/evidence-db.tar.gz)、[文件校验清单](../examples/SHA256SUMS)、[恢复后重验](restored.log) |

## 测试范围

| 测试集 | 通过 | 失败 | 跳过 | 命令和记录 |
|---|---:|---:|---:|---|
| discopt-calphad 固定提交的 tests 目录 | 465 | 0 | 0 | `.runtime/prolog-v1/venv/bin/python -m pytest -q .runtime/prolog-v1/upstream/discopt-calphad/tests`。[日志](upstream-tests.log) |
| Eigenius 的证书准入、见证哈希、机构返回契约和公理声明四组集成测试 | 47 | 0 | 0 | `bash scripts/test_kernel.sh`。[日志](kernel-tests.log) |
| 本项目 pytest | 17 | 0 | 0 | `bash scripts/check.sh`。[日志](regression.log) |

上表的 Eigenius 计数仅覆盖选定的四组上游测试。额外调用原生平台接口时，带类型的程序检查、运行轨迹和错误输入拒绝均有返回。另一个将自然语言文档转成结构化草稿的异步任务返回 Failed，取回任务结果后确认，本次输入没有可复用的词义判断记录，内核编译时也未启用实时词义判断模型（use-llm），未计入证明或材料实验的通过数。[附加接口诊断](platform-diagnostics/)

本次使用经 Git 提交和树哈希核对的本地源码镜像，以及按上游锁文件校验的 Python 包镜像。冷构建从 Rust 基础镜像编译。最终内核复用了该次冷构建生成的编译对象，重新编译有修改的源码。两份应用镜像的实际文件、已装系统包与记录的 Rust 依赖树均已检查。历史实现的名称可见于删除旧代码的补丁、差异记录及迁移说明。可运行服务使用 SWI-Prolog 9.0.4，检查时要求整数无界。

本地 Compose 使用与基线相同的服务隔离设置。Julia、R 和 OCI 外部 worker 启动需要另配宿主共享目录及运行环境，本次材料研究未使用这些 worker。旧版本标签、用户的其他服务和软件均予保留。

发行脚本在本仓库另起独立卷又实际运行一次，完成新会话、求解、验证及 Notebook 发布。[一键命令实测](one-click.log)
