"""Compare the final publication with immutable Eigenius layers, files and a fresh proof check."""

import argparse, importlib, json, tempfile
from pathlib import Path
from . import graph as g
from .research_loop import audit, dump, sha


def verify(run, domain="alloy", override=None):
    plug = importlib.import_module("domains." + domain + ".plugin")
    publication = json.loads((run / "conclusion.json").read_text())
    claim = override or publication["claim"]
    folder = run / publication["trial"]
    errors = plug.verify_claim(claim, folder)
    if errors:
        return errors
    errors = audit(run)
    if errors:
        return errors
    items = [json.loads(l) for l in (run / "ledger.jsonl").read_text().splitlines()]
    if not items:
        return ["empty research ledger"]
    terminal = items[-1]
    if (
        terminal["iri"] != publication["iri"]
        or json.loads((run / terminal["file"]).read_text())["content"] != claim
    ):
        errors.append("claim differs from committed conclusion")
    for item in items:
        obj = json.loads((run / item["file"]).read_text())
        data = obj["content"]
        if obj["stage"] in ("result", "prior_experiment"):
            raw = run / data["file"]
            if (
                not raw.is_file()
                or sha(raw) != data["digest"]
                or json.loads(raw.read_text()) != data["data"]
            ):
                errors.append("experiment differs from committed record: " + str(raw))
    if errors:
        return errors
    data = json.loads((folder / "result.json").read_text())
    from . import proofs
    docs = json.loads((folder / "proof.json").read_text())
    receipts = json.loads((folder / "receipts.json").read_text())
    if [doc["goal"] for doc in docs] != plug.expected_goals(data) or len(receipts) != len(docs):
        return ["proof statement mismatch"]
    try:
        for doc, receipt in zip(docs, receipts):
            proofs.replay(**doc, receipt=receipt)
    except (KeyError, RuntimeError, ValueError) as exc:
        return [str(exc)]
    return []


def bind(run, domain):
    plug = importlib.import_module("domains." + domain + ".plugin")
    pub = json.loads((run / "conclusion.json").read_text())
    folder = run / pub["trial"]
    data = json.loads((folder / "result.json").read_text())
    rec = plug.typed_result(data, sha(folder / "result.json"))
    loaded = g.commit(rec)
    program = g.identity_program(rec[g.CORE + "is_a"][0])
    validated = g.call("validate_program", json=json.dumps(program))
    if not validated.get("valid"):
        raise ValueError(validated)
    trace = g.call(
        "run_program", programJson=json.dumps(program), inputJson=json.dumps(rec)
    )
    if not trace.get("success") or not trace.get("traceIri"):
        raise ValueError(trace)
    dump(
        run / "kernel-calculation.json",
        {
            "record": rec,
            "load": loaded,
            "program": program,
            "checks": validated,
            "trace": trace,
            "meaning": "Typed transport of the external result digest; mathematical and solver checks are separate.",
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--domain", default="alloy")
    ap.add_argument("--bind", action="store_true")
    args = ap.parse_args()
    errors = verify(args.run, args.domain)
    if not errors and args.bind:
        bind(args.run, args.domain)
    print(json.dumps({"accepted": not errors, "errors": errors}, ensure_ascii=False))
    raise SystemExit(bool(errors))
