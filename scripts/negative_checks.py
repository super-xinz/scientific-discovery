"""Exercise the released verification entry point on disposable copies."""

from pathlib import Path
import argparse, json, os, shutil, subprocess, tempfile
from engine.verify_run import verify
from engine.research_loop import dump
from discopt.calphad import databases, equilibrium
from domains.alloy.alloy_tool import certificate_payload


def main(run):
    out = run / "negative-checks"
    out.mkdir(exist_ok=True)
    pub = json.loads((run / "conclusion.json").read_text())
    trial = run / pub["trial"]
    claim = pub["claim"]
    facts = []
    wrong = dict(
        claim,
        gamma_prime_fraction=0.45 if claim["gamma_prime_fraction"] != 0.45 else 0.46,
    )
    facts.append(
        dict(
            test="wrong_scientific_conclusion",
            input_claim=wrong,
            errors=verify(run, override=wrong),
        )
    )
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy"
        shutil.copytree(run, copy)
        (copy / pub["trial"] / "result.json").unlink()
        facts.append(
            dict(
                test="missing_scientific_evidence",
                removed=pub["trial"] + "/result.json",
                errors=verify(copy),
            )
        )
    f = out / "Inverse.lean"
    template = (trial / "Candidate.lean").read_text()
    f.write_text(
        template.replace("let f := (x - a) / (b - a)", "let f := (b - a) / (x - a)", 1)
    )
    r = subprocess.run(
        [os.environ["LEAN"], str(f)], capture_output=True, text=True, timeout=75
    )
    (out / "inverse-lean.log").write_text(r.stdout + r.stderr)
    if not r.returncode:
        raise ValueError("false lever passed")
    facts.append(
        dict(
            test="inverted_lever_rule",
            exit_code=r.returncode,
            errors=["see inverse-lean.log"],
        )
    )
    db = databases.load("alni_dupin")
    result = equilibrium(
        list(db.phase_models(("AL", "NI")).values()), x=0.30, T=1200.0, certify="none"
    )
    cert = result.certify(eps=1e-5, time_limit=0.05)
    raw = certificate_payload(cert)
    dump(
        out / "budget-limited-certificate.json",
        dict(
            input={"x_al": 0.3, "temperature_k": 1200, "per_price_seconds": 0.05},
            phases=[p.name for p in result.phases],
            certificate=raw,
        ),
    )
    for item in facts:
        if not item["errors"]:
            raise ValueError(item)
    dump(out / "results.json", facts)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("run", type=Path)
    main(a.parse_args().run)
