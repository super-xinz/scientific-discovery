"""Exercise the released verification entry point on disposable copies."""

from pathlib import Path
import argparse, json, shutil, subprocess, sys, tempfile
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
    from engine import proofs
    from domains.alloy import verify as gates
    goal = gates.law()
    literal = goal[proofs.T+"App-arg"]
    names, relations = json.loads(literal[proofs.T+"LitString-value"])
    def invert(term):
        if isinstance(term,list):
            if term and term[0]=="div":
                term[1],term[2]=term[2],term[1]
            else:
                for child in term:
                    invert(child)
    invert(relations)
    wrong_goal=proofs.field_goal(names,relations)
    try:
        proofs.submit(wrong_goal,proofs.propose(wrong_goal,["ordered_field"]))
    except ValueError as exc:
        facts.append(dict(test="inverted_lever_rule",errors=[exc.args[0]]))
    else:
        raise AssertionError("inverted law accepted")
    with tempfile.TemporaryDirectory() as tmp:
        copy=Path(tmp)/"case"
        shutil.copytree(run,copy)
        (copy/"baseline/result.json").unlink()
        facts.append(dict(test="missing_benchmark",errors=verify(copy)))
    for name, filename in [("changed_steps","proof.json"),("changed_receipt","receipts.json")]:
        with tempfile.TemporaryDirectory() as tmp:
            copy=Path(tmp)/"case"
            shutil.copytree(run,copy)
            path=copy/pub["trial"]/filename
            path.write_text(path.read_text().replace("ordered_field","replacement").replace("sha256:","different:",1))
            facts.append(dict(test=name,errors=verify(copy)))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(__file__).resolve().parents[1]
        for module in ("engine","domains"):
            shutil.copytree(root/module,Path(tmp)/module,ignore=shutil.ignore_patterns("__pycache__"))
        policy_path=Path(tmp)/"domains/alloy/policy.json"
        policy=json.loads(policy_path.read_text())
        policy["target"]=[0.39,0.61]
        dump(policy_path,policy)
        result=subprocess.run([sys.executable,"-m","engine.verify_run",str(run.resolve())],
                              cwd=tmp,capture_output=True,text=True)
        receipt=json.loads(result.stdout)
        if result.returncode!=1 or receipt["errors"]!=["policy_changed"]:
            raise AssertionError(receipt)
        facts.append(dict(test="different_policy",policy=policy,errors=receipt["errors"],stdout=result.stdout))
    raw=json.loads((trial/"result.json").read_text())
    raw["certificate"]["lower_bounds"].pop(next(iter(raw["certificate"]["lower_bounds"])))
    facts.append(dict(test="incomplete_phase_certificate",errors=gates.check(raw,claim["x_al"])))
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
    raw_result=json.loads((trial/"result.json").read_text())
    raw_result["certificate"]=raw
    facts.append(dict(test="unfinished_search",errors=gates.check(raw_result,claim["x_al"])))
    for item in facts:
        if not item["errors"]:
            raise ValueError(item)
    dump(out / "results.json", facts)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("run", type=Path)
    main(a.parse_args().run)
