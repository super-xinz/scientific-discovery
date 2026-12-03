"""Build the curve and the native notebook from solver outputs for this run."""

import argparse, json, uuid
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from .alloy_tool import calculate, POLICY
from engine.research_loop import dump
from engine import graph as g


def draw_curve(run, a, x, y):
    for family in ("Noto Sans CJK SC", "Hiragino Sans GB", "Microsoft YaHei", "STHeiti"):
        if any(font.name == family for font in font_manager.fontManager.ttflist):
            break
    else:
        family = None
    labels = (
        ("目标区间", "discopt 局部平衡", "基准（已验证）", "候选成分（已验证）", "合金中铝的原子摩尔分数", "γ′ 相摩尔分数（按原子数计）")
        if family else
        ("Target range", "discopt local equilibrium", "Certified baseline", "Certified candidate", "Overall Al atomic mole fraction", "γ′ mole fraction (atom basis)")
    )
    fig, ax = plt.subplots(figsize=(7.8, 4.5), layout="constrained")
    ax.axhspan(*POLICY["target"], color="#e4f3e9", label=labels[0])
    ax.plot(a[:, 0], a[:, 1], ".-", color="#24639b", label=labels[1])
    ax.scatter(
        a[:, 0],
        a[:, 2],
        s=44,
        facecolors="none",
        edgecolors="#56737e",
        label="pycalphad",
    )
    if (run / "baseline/result.json").exists():
        base = json.loads((run / "baseline/result.json").read_text())
        bx = base["input"]["x_al"]
        bf = next(s["fraction"] for s in base["sets"] if s["phase"] == "gamma_prime")
        ax.scatter(
            bx, bf, marker="X", c="#bd4e28", s=90, zorder=5, label=labels[2]
        )
    ax.scatter(
        x, y, c="#126748", marker="D", s=70, zorder=5, label=labels[3]
    )
    ax.set(
        xlabel=labels[4],
        ylabel=labels[5],
        ylim=(0, 1),
    )
    ax.legend(frameon=False, fontsize=9)
    if family:
        ax.xaxis.label.set_fontfamily(family)
        ax.yaxis.label.set_fontfamily(family)
        for label in ax.get_legend().get_texts():
            label.set_fontfamily(family)
    fig.savefig(run / "curve.png", dpi=190)
    plt.close(fig)


def present(run):
    pub = json.loads((run / "conclusion.json").read_text())
    folder = run / pub["trial"]
    r = json.loads((folder / "result.json").read_text())
    sets = {s["phase"]: s for s in r["sets"]}
    x = r["input"]["x_al"]
    y = sets["gamma_prime"]["fraction"]
    rawdir = run / "curve"
    rawdir.mkdir(exist_ok=True)
    rows = []
    for i, v in enumerate(
        np.linspace(
            sets["gamma"]["x_al"] + 0.002, sets["gamma_prime"]["x_al"] - 0.002, 11
        )
    ):
        raw = calculate(float(v), False)
        dump(rawdir / f"point-{i:02d}.json", raw)
        if raw["certificate"]["level"] != "STABILITY_SEARCHED":
            raise ValueError(raw["certificate"])
        f = sum(s["fraction"] for s in raw["sets"] if s["phase"] == "gamma_prime")
        cross = sum(
            s["fraction"]
            for s in raw["cross_validation"]["sets"]
            if s["phase"] == "gamma_prime"
        )
        rows.append((v, f, cross))
    a = np.array(rows)
    np.savetxt(
        run / "curve.csv",
        a,
        delimiter=",",
        header="x_Al,discopt_f_gamma_prime,pycalphad_f_gamma_prime",
        comments="",
    )
    draw_curve(run, a, x, y)
    p = json.loads((folder / "proposal.json").read_text())
    c = r["certificate"]
    dump(folder / "certificate.json", c)
    ref = next(s for s in r["cross_validation"]["sets"] if s["phase"] == "gamma_prime")
    a0, b0 = sets["gamma"]["x_al"], sets["gamma_prime"]["x_al"]
    bounds = [a0 + t * (b0 - a0) for t in POLICY["target"]]
    report = f"""# 1200 K 下 Ni–Al 合金的 γ/γ′ 平衡

在 101325 Pa 下，候选成分 **Ni–{100 * x:.6f} at.% Al** 的模型平衡仅包含 γ 和 γ′。discopt 得到的 γ′ 原子摩尔分数为 **{y:.9f}**，pycalphad 复算为 **{ref["fraction"]:.9f}**。两者的绝对差为 {abs(ref["fraction"] - y):.2g}。项目要求为 0.40 至 0.60，偏好值为 0.50。

| 平衡量 | γ | γ′ |
|---|---:|---:|
| 相内 Al 原子摩尔分数 | {a0:.9f} | {b0:.9f} |
| 相摩尔分数 | {sets["gamma"]["fraction"]:.9f} | {y:.9f} |

两套计算均使用 `alni_dupin`，TDB 的 SHA-256 为 `{r["database_sha256"]}`。本轮使用 discopt-calphad {r["versions"]["discopt-calphad"]}、discopt {r["versions"]["discopt"]} 和 pycalphad {r["versions"]["pycalphad"]}。

## 从基准点到候选点

{p["revision"]} [基准实验原始输出](baseline/result.json)

两相共存时，物质守恒给出整体成分与相分数的线性关系。将实际系线端点代入，目标区间对应的整体 Al 含量约为 {bounds[0] * 100:.4f} 至 {bounds[1] * 100:.4f} at.%。区间端点是系线推算值。图中 11 个扫描点分别由两套求解器计算，局部稳定性扫描与单独进行全局定价的候选点分别标注。

![两套求解器的成分扫描](curve.png)

## 验证凭证

- Eigenius 保存科研问题、知识来源、修正假设、原始结果摘要和证据依赖。可凭每条记录的 IRI 和 layer 查看当时的内容。[图谱回执](ledger.jsonl)
- ISO Prolog 对任意满足两相端点顺序的有理数证明杠杆定律给出的分数在 0 到 1 之间，且满足物质守恒。数值定理另行检查求解器输出的小数、目标区间和相分数误差容限。[证明文件]({folder.name}/proof.json) · [检查器回执]({folder.name}/receipts.json)
- 全局证书为 **{c["level"]}**。逐相容限 ε = {c["eps"]:.1g} RT；在本次一摩尔原子输入下，平衡 Gibbs 能与模型内全局最优值的差不超过 {c["gap_bound"]:.9g} RT，即 {c["gap_bound_J"]:.6g} J。这个上界约束能量，未给出相分数的误差界。[逐相证书]({folder.name}/certificate.json) · [两套求解器原始输出]({folder.name}/result.json)
- {", ".join(r["considered"])} 全部参与竞争。BCC_A2 与 BCC_B2 的证书仅覆盖公式单元占位率至少为 0.5 的区域。γ 与 γ′ 通过 FCC 母相和置换亚点阵的有序度识别。
- 两套求解器使用相同的 alni_dupin 参数。结论适用于此二元热力学模型；现实合金的组织、力学性能和加工工艺仍需实验评价。[热力学评估](https://doi.org/10.1016/S0364-5916(01)00049-9) · [官方对照算例](https://kitchingroup.cheme.cmu.edu/discopt-calphad/notebooks/03_order_disorder/)
"""
    (run / "report.md").write_text(report)
    cells = []

    def cell(t, s):
        cells.append({"id": str(uuid.uuid4()), "type": t, "source": s})

    question = json.loads(
        sorted((run / "records").glob("*-question.json"))[0].read_text()
    )["content"]["question"]
    cell("markdown", "## 研究命题\n" + question)
    cell(
        "markdown",
        "## 知识来源\n[Dupin 等人的热力学评估](https://doi.org/10.1016/S0364-5916(01)00049-9)提供模型参数。[上游算例](https://kitchingroup.cheme.cmu.edu/discopt-calphad/notebooks/03_order_disorder/)提供同温同压下的基准。",
    )
    cell("markdown", "## 假设与修正\n" + p["revision"] + "\n\n" + p["hypothesis"])
    cell("markdown", "## 推导\n" + p["rationale"])
    cell(
        "markdown",
        f"## 独立验证\nISO Prolog 已检查杠杆定律与本次有理数目标约束。{c['level']}，一摩尔输入的能量差上界 {c['gap_bound_J']:.6g} J。BCC_A2、BCC_B2 最低占位率 0.5。",
    )
    cell(
        "markdown",
        f"## 候选成分\nNi–{100 * x:.6f} at.% Al。γ′ 分数为 {y:.9f}，pycalphad 得到 {ref['fraction']:.9f}。",
    )
    ns = g.NS
    cell(
        "eigenql",
        f'MATCH "{ns}Record"(?r) {{ "{ns}stage": ?stage, "{ns}sha256": ?hash }}\nWHERE ?r = "{pub["iri"]}"\nRETURN [] {{ stage: ?stage, sha256: ?hash, record: ?r }}',
    )
    dump(
        run / "notebook.json",
        dict(
            format_version=1, meta={"title": f"F-Scientist · Ni–Al · {run.name}"}, cells=cells
        ),
    )
    from .chart import attach

    attach(run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    present(ap.parse_args().run)
