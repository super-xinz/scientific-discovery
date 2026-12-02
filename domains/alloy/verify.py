"""Independent gates for a fixed policy; the planner only supplies one scalar."""

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = json.loads((ROOT / "policy.json").read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(result, x):
    errors = []

    def gate(ok, key, observed, expected, kind):
        if not ok:
            errors.append(
                dict(
                    stage="verify_result",
                    constraint_id=key,
                    observed=observed,
                    expected=expected,
                    error_type=kind,
                )
            )

    inp, cert = result["input"], result["certificate"]
    gate(
        inp["x_al"] == x
        and inp["x_ni"] == 1 - x
        and inp["temperature_k"] == P["temperature_k"]
        and inp["pressure_pa"] == P["pressure_pa"]
        and inp["database"] == P["database"]
        and list(inp["system"]) == P["system"],
        "fixed_conditions",
        inp,
        P["system"],
        "type_or_input",
    )
    gate(
        result["database_sha256"] == P["database_sha256"],
        "database",
        result["database_sha256"],
        P["database_sha256"],
        "missing_evidence",
    )
    gate(
        result["considered"] == P["phases"]
        and set(result["applicability"]) == set(P["phases"])
        and set(result["applicability"].values()) == {"ok"},
        "phase_coverage",
        result["considered"],
        P["phases"],
        "incomplete_verification",
    )
    bounds = cert["lower_bounds"]
    def finite(v):
        return type(v) in (float,int) and math.isfinite(v)
    full_bounds = set(bounds) == set(P["phases"]) and all(finite(v) for v in bounds.values())
    consistent_gap = (full_bounds and all(finite(cert.get(k)) for k in
                      ("gap_bound","worst_lb","residual","n_total_max","primal_infeasibility"))
                      and cert["worst_lb"] == min(bounds.values())
                      and cert["n_total_max"] > 0 and cert["residual"] >= 0
                      and cert["gap_bound"] == cert["residual"] + cert["n_total_max"] * max(0,-cert["worst_lb"]))
    gate(
        cert["level"] in ("CERTIFIED_TO_TOLERANCE", "GLOBALLY_CERTIFIED")
        and type(cert["gap_bound"]) in (int, float)
        and math.isfinite(cert["gap_bound"])
        and cert["T"] == P["temperature_k"]
        and inp.get("certify") is True
        and cert["gap_bound"] >= 0
        and 0 < cert["eps"] <= P["eps_RT"]
        and consistent_gap
        and set(bounds) == set(P["phases"])
        and all(type(v) in (int, float) and math.isfinite(v) and v >= -cert["eps"] for v in bounds.values())
        and cert["primal_infeasibility"] <= P["balance_tol"],
        "global_certificate",
        cert,
        "all phase lower bounds ≥ −ε",
        "incomplete_verification",
    )
    main = result["sets"]
    ref = result["cross_validation"]["sets"]
    for name, sets in [("discopt", main), ("pycalphad", ref)]:
        phases = sorted(s["phase"] for s in sets)
        gate(
            phases == P["allowed"],
            name + ".phase_set",
            phases,
            P["allowed"],
            "constraint_violation",
        )
        total = sum(s["fraction"] for s in sets)
        mix = sum(s["fraction"] * s["x_al"] for s in sets)
        gate(
            abs(total - 1) <= P["balance_tol"] and abs(mix - x) <= P["balance_tol"],
            name + ".balance",
            [total, mix],
            [1, x],
            "reasoning_error",
        )
    if (
        sorted(s["phase"] for s in main) == P["allowed"]
        and sorted(s["phase"] for s in ref) == P["allowed"]
    ):
        gamma, gp = sorted(main, key=lambda s: s["phase"])
        key = lambda s: s["phase"]
        for a, b in zip(sorted(main, key=key), sorted(ref, key=key)):
            gate(
                abs(a["fraction"] - b["fraction"]) <= P["cross_f_tol"]
                and abs(a["x_al"] - b["x_al"]) <= P["cross_x_tol"],
                "cross_validation." + a["phase"],
                [a["x_al"], a["fraction"]],
                [b["x_al"], b["fraction"]],
                "incomplete_verification",
            )
        lo, hi = gamma["x_al"], gp["x_al"]
        f = gp["fraction"]
        lever = (x - lo) / (hi - lo) if hi > lo else None
        gate(
            lever is not None and lo < x < hi and abs(lever - f) <= P["balance_tol"],
            "lever",
            lever,
            f,
            "reasoning_error",
        )
        gate(
            P["target"][0] <= f <= P["target"][1],
            "gamma_prime_fraction",
            f,
            P["target"],
            "constraint_violation",
        )
    return errors


def rat(value):
    q = Fraction(str(value))
    return ["rat", q.numerator, q.denominator]


def fraction(a, x, b):
    return ["div", ["sub", x, a], ["sub", b, a]]


def law():
    from engine.proofs import field_goal
    a, x, b = (["var", k] for k in ("a", "x", "b"))
    f = fraction(a, x, b)
    balance = ["add", ["mul", ["sub", rat(1), f], a], ["mul", f, b]]
    return field_goal(["a", "x", "b"], [["lt",rat(0),f],["lt",f,rat(1)],["eq",x,balance]])


def candidate(result):
    from engine.proofs import field_goal
    gamma, gp = sorted(result["sets"], key=lambda s: s["phase"])
    a, x, b, f = map(rat, (gamma["x_al"], result["input"]["x_al"], gp["x_al"], gp["fraction"]))
    delta = ["sub", fraction(a,x,b), f]
    return field_goal([], [["lt",a,x],["lt",x,b],["le",rat(P["target"][0]),f],
                           ["le",f,rat(P["target"][1])],["le",rat(-P["balance_tol"]),delta],
                           ["le",delta,rat(P["balance_tol"])]])


def prove(result, out):
    from engine import proofs
    from engine.research_loop import dump
    goals = [law(), candidate(result)]
    from engine.propose import search
    documents = [dict(goal=g, proof=search(g)) for g in goals]
    if any(doc["proof"] is None for doc in documents):
        raise ValueError("no_proof_found")
    receipts = [proofs.submit(**doc) for doc in documents]
    dump(out / "proof.json", documents)
    dump(out / "receipts.json", receipts)
    return {"source_sha256":digest(out/"proof.json"), "log_sha256":digest(out/"receipts.json")}


def verify_claim(claim, folder):
    path = folder / "result.json"
    if not path.is_file() or digest(path) != claim["result_sha256"]:
        return ["missing_or_changed_experiment"]
    result = json.loads(path.read_text())
    errors = check(result, claim["x_al"])
    if errors:
        return errors
    measured = next(
        s["fraction"] for s in result["sets"] if s["phase"] == "gamma_prime"
    )
    if claim["gamma_prime_fraction"] != measured or claim["phases"] != sorted(
        s["phase"] for s in result["sets"]
    ):
        return ["conclusion_contradicts_experiment"]
    if digest(ROOT / "policy.json") != claim["policy_sha256"]:
        return ["policy_changed"]
    for key, name in [("source_sha256", "proof.json"), ("log_sha256", "receipts.json")]:
        if (
            not (folder / name).is_file()
            or digest(folder / name) != claim["proof"][key]
        ):
            return ["missing_or_changed_proof"]
    return []
