"""Publish measured scan points for Eigenius's native line-chart cell."""

import hashlib, json, uuid
from engine import graph as g
from engine.research_loop import dump


def attach(run):
    docs = []
    ns = "urn:research:plot:"
    props = {
        "run": "string",
        "al": "float",
        "fraction": "float",
        "series": "string",
        "source": "string",
    }
    for k, t in props.items():
        docs.append(
            {
                "@id": ns + k,
                g.CORE + "is_a": [g.CORE + "Property"],
                g.CORE + "short_name": k,
                g.CORE + "description": k,
                g.CORE + "data_type": g.CORE + t,
            }
        )
    docs.append(
        {
            "@id": ns + "Point",
            g.CORE + "is_a": [g.CORE + "Class"],
            g.CORE + "short_name": "Point",
            g.CORE + "description": "Ni–Al composition sweep",
            g.CORE + "requires": [ns + k for k in props],
        }
    )
    for path in sorted((run / "curve").glob("point-*.json")):
        r = json.loads(path.read_text())
        for name, sets in [
            ("discopt", r["sets"]),
            ("pycalphad", r["cross_validation"]["sets"]),
        ]:
            docs.append(
                {
                    "@id": ns + run.name + ":" + path.stem + ":" + name,
                    g.CORE + "is_a": [ns + "Point"],
                    ns + "run": run.name,
                    ns + "al": r["input"]["x_al"],
                    ns + "fraction": sum(
                        s["fraction"] for s in sets if s["phase"] == "gamma_prime"
                    ),
                    ns + "series": name,
                    ns + "source": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    receipt = g.commit(docs)
    dump(run / "curve-layer.json", receipt)
    q = f'MATCH "{ns}Point"(?r) {{ "{ns}run": ?run, "{ns}al": ?x, "{ns}fraction": ?y, "{ns}series": ?s }}\nWHERE ?run = "{run.name}"\nRETURN [] {{ al: ?x, fraction: ?y, solver: ?s }}\nORDER BY ?x'
    n = json.loads((run / "notebook.json").read_text())
    n["cells"] = [c for c in n["cells"] if c["type"] != "chart"]
    n["cells"].insert(
        -1,
        dict(
            id=str(uuid.uuid4()),
            type="chart",
            query=q,
            chart_kind="line",
            x_column="al",
            y_column="fraction",
            series_column="solver",
            title="整体 Al 原子摩尔分数与 γ′ 相分数",
        ),
    )
    dump(run / "notebook.json", n)
