# 上游项目与数据

本项目的科研调度、适配器与示例按根目录 LICENSE 发布。安装脚本按下表获取第三方实现。各自的代码、数据库与引用材料适用其原有条款。

| 用途 | 来源及版本 | 许可或来源记录 |
|---|---|---|
| 知识图谱、ESL、MCP、Notebook | [Eigenius，7e308c3](https://github.com/eigenius/eigenius/tree/7e308c322bfd34d0a9129bbc2750c08c71f9d2f0) | [Apache-2.0](licenses/eigenius.txt) · [NOTICE](licenses/eigenius-NOTICE.txt) |
| 相平衡及模型最优性证书 | [discopt-calphad，676b808](https://github.com/jkitchin/discopt-calphad/tree/676b808d4fa5fa6206503d22198b13d6baed9270) | [MIT](licenses/discopt-calphad.txt) |
| 交叉验证与 TDB 数据 | [pycalphad 与数据库源文件](https://github.com/pycalphad/pycalphad/blob/2d4c744ddb890e179542894d070150797e13b325/pycalphad/tests/databases/alni_dupin_2001.tdb) | [数据库描述、文献与 SHA-256](../domains/alloy/database.json) |
| 有理数定理与数值约束 | [Lean 4.36.0](https://github.com/leanprover/lean4/releases/tag/v4.36.0) | [Lean 许可](https://github.com/leanprover/lean4/blob/v4.36.0/LICENSE) |

Python 依赖版本取自上述固定提交的 discopt-calphad/uv.lock。源树、Python 环境、Docker 镜像和 Codex 登录凭据由使用者在本机管理。
