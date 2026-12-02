import json, sys
from pathlib import Path
from . import verify

ROOT = Path(__file__).resolve().parent
policy = verify.P
variable = "x_al"
tool_description = "可提交一个 0 到 1 之间的整体 Al 原子摩尔分数 x_al。求解器返回所有平衡组成集、分数、证书和独立计算结果。"


def command(value):
    return [sys.executable, str(ROOT / "alloy_tool.py"), str(value)]


def valid_input(value):
    return type(value) in (float, int) and 0 < value < 1


def evaluate(result, value):
    return verify.check(result, value)


def final_claim(result, folder):
    proof = verify.prove(result, folder)
    return dict(
        x_al=result["input"]["x_al"],
        gamma_prime_fraction=next(
            s["fraction"] for s in result["sets"] if s["phase"] == "gamma_prime"
        ),
        phases=sorted(s["phase"] for s in result["sets"]),
        proof=proof,
        result_sha256=verify.digest(folder / "result.json"),
        policy_sha256=verify.digest(ROOT / "policy.json"),
    )


def verify_claim(claim, folder):
    return verify.verify_claim(claim, folder)


def input_value(result):
    return result["input"]["x_al"]


def typed_result(result, digest):
    from engine import graph as g

    a = "urn:research:alloy:"
    return {
        "@id": a + "calc_" + digest,
        g.CORE + "is_a": [a + "Calculation"],
        a + "x_al": result["input"]["x_al"],
        a + "temperature_k": result["input"]["temperature_k"],
        a + "source_digest": digest,
    }


def reprove(result, folder):
    return verify.prove(result, folder)


def validate_plan(value):
    """Type-check the proposed conditions and check the domain law before allocating solver time."""
    import os, subprocess
    from engine import graph as g

    a = "urn:research:alloy:"
    inp = {
        "@id": a + "proposed",
        g.CORE + "is_a": [a + "ExperimentInput"],
        a + "temperature_k": policy["temperature_k"],
        a + "x_al": float(value),
    }
    checks = g.call("load", json=json.dumps(inp), autoCommit=False)
    proof = ROOT / "proofs/Lever.lean"
    completed = subprocess.run(
        [os.environ.get("LEAN", "lean"), "-DwarningAsError=true", str(proof)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return {
        "accepted": bool(checks.get("success")) and completed.returncode == 0,
        "structural_check": checks,
        "law_sha256": verify.digest(proof),
        "lean_exit": completed.returncode,
        "lean_output": completed.stdout + completed.stderr,
        "scope": "检查计算条件的类型及二元系线定律；假设是否适用于该候选仍待实验。",
    }
