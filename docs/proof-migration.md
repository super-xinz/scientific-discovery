# 证明路径迁移对照

对照基线为 scientific-discovery 的 `v0.1.0` 和 Eigenius 的 `7e308c322bfd34d0a9129bbc2750c08c71f9d2f0`。两个版本的证明格式不兼容。历史实验可从该标签检出。

| 职责 | 基线入口与实际行为 | 新入口与验收 |
|---|---|---|
| 表达目标 | 图谱声明的 `eigentt:proposition` 经 `decode_type` 外化为目标类型。材料插件另行生成宿主机定理文件 | 领域在同一图谱属性提交目标，`engine.proofs.submit` 单独提交证明。具名个体、依赖函数和投影由 `scripts.proof_smoke` 检查 |
| 提出证明 | 平台编写侧生成导出数据。合金插件拼接定理模板 | `engine.propose.search` 对引入、引用、函数应用、自反性和有理数关系给出候选。也能通过 `submit(goal, proof)` 直接提交证明树。搜索耗尽抛出预算错误 |
| 读前提与绑定变量 | 前端导出的声明在内核按公理白名单和目标类型检查。四个默认公理由 Rust 固定，环境级授权并未进入实际检查 | Rust 从内核所在图层读取有 IRI 的命题和证明。可引用的外部前提须有该图层认可的 Verified witness。局部假设随 Π 引入，引用按索引解析。证明树绑定原生目标摘要 |
| 授予验证状态 | 内核 AutoOnLoad 调用机构，检查成功后产生带 judgement 的 VerificationTrace，材料的外部日志自身无此权力 | 同一机构接口和图谱见证机制。Prolog 仅接收数据。内核签发轨迹，记录输入层、证明、规则摘要和解释器版本。未知命题、错误证明、缺失前提或预算耗尽均无法获得轨迹 |
| 精确算术 | 宿主机上的一般定理和具体数值定理 | 杠杆定律使用任意有序有理数变量。检查器把有序变量改写为任意原点加严格正的间距，展开多项式并检查等式及符号。数值目标从保存的小数生成精确分数，用整数交叉相乘。测试包括超过 64 位的中间结果和边界两侧 |
| 命名谓词 | 上游演示把具名个体的数值和谓词定义放在编写侧的镜像文件中，图谱只声明符号类型 | 对应演示的两条原始记录、字段和范围在只读 `platform/prolog/definitions.json` 中，纳入规则摘要。检查一个个体的证明换绑到另一个个体会被拒绝 |
| 重放 | 合金报告回查图层与原始文件，然后重生成定理；平台样例另有原生验证轨迹 | 回查目标层、证明载荷及签发轨迹所在层，重建研究目标，重新提交给内核。证明、政策或规则身份不匹配时拒绝复查 |
| 查询外部表示 | 上游声明了 which_axioms，但处理器返回 NotImplemented。reify 也未实现；提取序列化载荷可用 | 保留提取载荷接口。授权前提记录在证明数据，机构不开放动态添加规则的 API |

`platform/prolog/core.pl` 使用 ISO 通用核心谓词。推理步数限制和解释器启动位于 `driver.pl`；JSON、子进程时限与摘要计算位于适配层。发行镜像固定 Debian 的 SWI-Prolog 9.0.4 包，并要求无界整数支持。数值符号判定只接受有充分代数证据的关系，拒绝一份证明不能推出目标为假。[ISO/IEC 13211-1](https://www.iso.org/standard/21413.html) · [SWI 整数语义](https://www.swi-prolog.org/pldoc/man?section=artypes)

上游的类型外化、注册和见证签发分别可从以下源码追踪。[命题外化](https://github.com/eigenius/eigenius/blob/7e308c322bfd34d0a9129bbc2750c08c71f9d2f0/crates/eigenius-lean/src/externalize.rs) · [机构与公理策略](https://github.com/eigenius/eigenius/blob/7e308c322bfd34d0a9129bbc2750c08c71f9d2f0/crates/eigenius-lean/src/institution.rs) · [见证准入](https://github.com/eigenius/eigenius/blob/7e308c322bfd34d0a9129bbc2750c08c71f9d2f0/kernel/src/layer/witness_admission.rs)
