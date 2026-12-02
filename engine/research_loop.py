"""LLM proposes experiments. Trusted plugins execute, verify and publish evidence."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

from . import graph as g

ROOT = Path(__file__).resolve().parents[1]


def dump(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(run, stage, payload, parents=()):
    folder = run / "records"
    key = f"{len(list(folder.glob('*.json'))) + 1:03d}-{stage}"
    path = folder / (key + ".json")
    dump(path, {"stage": stage, "depends_on": list(parents), "content": payload})
    resource = {
        "@id": g.NS + run.name + ":" + key,
        g.CORE + "is_a": [g.NS + "Record"],
        g.NS + "stage": stage,
        g.NS + "payload": path.read_text(),
        g.NS + "sha256": sha(path),
    }
    if parents:
        resource[g.NS + "parent"] = parents[-1]
    receipt = g.commit(resource)
    with (run / "ledger.jsonl").open("a") as f:
        f.write(
            json.dumps(
                dict(
                    iri=resource["@id"],
                    file=str(path.relative_to(run)),
                    sha256=sha(path),
                    layer=receipt["layerId"],
                )
            )
            + "\n"
        )
    return resource["@id"]


def audit(run):
    errors = []
    seen = set()
    for line in (run / "ledger.jsonl").read_text().splitlines():
        item = json.loads(line)
        file = run / item["file"]
        if not file.is_file() or sha(file) != item["sha256"]:
            errors.append(item["file"])
            continue
        r = g.call("inspect", iri=item["iri"], atLayer=item["layer"])
        if not r.get("found") or r["resource"].get(g.NS + "sha256") != sha(file):
            errors.append(item["iri"])
        if not set(json.loads(file.read_text())["depends_on"]) <= seen:
            errors.append("unresolved parent")
        seen.add(item["iri"])
    return errors


def plan(context, folder, timeout):
    props = {
        k: {"type": "string"}
        for k in ("hypothesis", "rationale", "experiment", "revision")
    }
    props.update(
        value={"type": "number"},
        sources={"type": "array", "items": {"type": "string"}},
        compatible={"type": "boolean"},
    )
    schema = {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }
    prompt = (
        "你是计算科研人员。读取本轮提供的研究问题、知识来源、固定约束和既往实测反馈。"
        "自主选择一个最值得计算的参数值，提出可检验的假设、简短的科学依据及实验。"
        "如有失败，解释本轮修改了什么。sources 引用资料 id。若用户问题与固定政策冲突，返回 compatible=false。"
        "请调用 Eigenius inspect 读取 knowledge_iri 并核对知识来源。中文回答。\n"
        + json.dumps(context, ensure_ascii=False)
    )
    (folder / "prompt.txt").write_text(prompt)
    with tempfile.TemporaryDirectory(prefix="research-planner-") as tmp:
        t = Path(tmp)
        dump(t / "schema.json", schema)
        args = [
            "codex",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--disable", "shell_tool",
            "--disable", "apps",
            "--disable", "multi_agent",
            "--enable", "skip_host_skill_discovery",
            "-c", 'web_search="disabled"',
            "-s",
            "read-only",
            "-C",
            tmp,
            "-c",
            f'mcp_servers.eigenius.url="{g.BASE}/mcp"',
            "-c",
            'mcp_servers.eigenius.default_tools_approval_mode="approve"',
            "-c",
            'mcp_servers.eigenius.enabled_tools=["eigenius_inspect","eigenius_get_schema","eigenius_health"]',
            "--output-schema",
            str(t / "schema.json"),
            "-o",
            str(t / "answer.json"),
            "--json",
            "-",
        ]
        with (
            (folder / "agent.jsonl").open("w") as stdout,
            (folder / "agent.log").open("w") as stderr,
        ):
            subprocess.run(
                args,
                input=prompt,
                text=True,
                stdout=stdout,
                stderr=stderr,
                timeout=timeout,
                check=True,
            )
        return json.loads((t / "answer.json").read_text())


def run_research(domain, question, run):
    plugin = importlib.import_module("domains." + domain + ".plugin")
    policy = plugin.policy
    run.mkdir(parents=True, exist_ok=False)
    (run / "records").mkdir()
    deadline = time.monotonic() + policy["max_seconds"]

    def remaining():
        return max(0.01, deadline - time.monotonic())

    g.commit(g.schema())
    q = record(run, "question", {"question": question, "policy": policy})
    knowledge = json.loads((plugin.ROOT / "knowledge.json").read_text())
    k = record(run, "knowledge", knowledge, [q])
    context = dict(
        question=question,
        knowledge=knowledge,
        knowledge_iri=k,
        policy=policy,
        tool=plugin.tool_description,
        history=[],
    )
    parent = k
    if hasattr(plugin, "benchmark"):
        value = plugin.benchmark()
        computed = subprocess.run(plugin.command(value), capture_output=True, timeout=min(620,remaining()), check=True)
        prior = json.loads(computed.stdout)
        baseline = run / "baseline"
        baseline.mkdir()
        (baseline / "result.json").write_bytes(computed.stdout)
        (baseline / "solver.log").write_bytes(computed.stderr)
        observed = record(
            run,
            "prior_experiment",
            {
                "file": "baseline/result.json",
                "digest": sha(baseline / "result.json"),
                "source": "native reproduction",
                "data": prior,
            },
            [k],
        )
        feedback = plugin.evaluate(prior, value)
        for err in feedback:
            err.update(claim_id=observed, related_evidence=[observed])
        parent = record(
            run,
            "error" if feedback else "verification",
            {"candidate": value, "errors": feedback},
            [observed, q],
        )
        dump(
            baseline / "verification.json",
            {"errors": feedback, "accepted": not feedback},
        )
        context["history"].append(
            {"source": "reproduced benchmark", "result": prior, "errors": feedback}
        )
    for n in range(1, policy["max_trials"] + 1):
        folder = run / f"trial-{n:02d}"
        folder.mkdir()
        proposal = plan(context, folder, min(300, remaining()))
        dump(folder / "proposal.json", proposal)
        if context["history"]:
            parent = record(
                run,
                "revision",
                {"change": proposal["revision"], "new_input": proposal["value"]},
                [parent],
            )
        h = record(run, "hypothesis", proposal, [k, parent] if k != parent else [k])
        if not proposal["compatible"]:
            raise ValueError("question outside the fixed domain policy")
        value = proposal["value"]
        references = {s["id"] for s in knowledge}
        reasons = []
        if not proposal["sources"] or not set(proposal["sources"]) <= references:
            reasons.append("missing_source")
        if not plugin.valid_input(value):
            reasons.append("invalid_experiment_input")
        preflight = {}
        if not reasons:
            preflight = plugin.validate_plan(value)
            if not preflight["accepted"]:
                reasons.append("reasoning_preflight_failed")
        reasoning = record(
            run,
            "reasoning",
            {
                "rationale": proposal["rationale"],
                "source_ids": proposal["sources"],
                "preflight": preflight,
                "errors": reasons,
            },
            [h, k],
        )
        if reasons:
            parent = record(run, "error", reasons, [reasoning])
            context["history"].append({"proposal": proposal, "errors": reasons})
            continue
        exp = record(
            run,
            "experiment",
            {"design": proposal["experiment"], "input": {plugin.variable: value}},
            [reasoning],
        )
        with (folder / "solver.log").open("w") as err:
            r = subprocess.run(
                plugin.command(value),
                capture_output=False,
                stdout=subprocess.PIPE,
                stderr=err,
                timeout=min(620, remaining()),
            )
        if r.returncode:
            feedback = {
                "error_type": "execution_error",
                "returncode": r.returncode,
                "stderr": (folder / "solver.log").read_text()[-3000:],
            }
            parent = record(run, "error", feedback, [exp])
            context["history"].append({"proposal": proposal, "errors": [feedback]})
            continue
        raw = folder / "result.json"
        raw.write_bytes(r.stdout)
        result = json.loads(r.stdout)
        evidence = record(
            run,
            "result",
            {"file": str(raw.relative_to(run)), "digest": sha(raw), "data": result},
            [exp],
        )
        errors = plugin.evaluate(result, value)
        for error in errors:
            error.update(claim_id=h, related_evidence=[evidence])
        verdict = record(
            run,
            "verification",
            {"errors": errors, "accepted": not errors},
            [evidence, q],
        )
        dump(folder / "verification.json", {"errors": errors, "accepted": not errors})
        if errors:
            parent = record(run, "error", errors, [verdict])
            context["history"].append(
                {"proposal": proposal, "result": result, "errors": errors}
            )
            continue
        claim = plugin.final_claim(result, folder)
        issues = plugin.verify_claim(claim, folder) + audit(run)
        if issues:
            raise ValueError(issues)
        proof = record(run, "proof", claim["proof"], [reasoning, evidence])
        end = record(run, "conclusion", claim, [verdict, proof, evidence])
        dump(
            run / "conclusion.json", {"claim": claim, "iri": end, "trial": folder.name}
        )
        print(run)
        return
    raise RuntimeError("experiment budget exhausted")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--domain", default="alloy")
    p.add_argument("--question")
    p.add_argument("--run-dir", type=Path)
    args = p.parse_args()
    plug = importlib.import_module("domains." + args.domain + ".plugin")
    dest = args.run_dir or ROOT / "runs" / ("r" + uuid.uuid4().hex)
    try:
        run_research(
            args.domain,
            args.question or (plug.ROOT / "research_task.md").read_text(),
            dest,
        )
    except FileExistsError:
        raise
    except Exception as exc:
        if dest.is_dir():
            dump(dest / "stopped.json", {"status": "stopped", "cause": str(exc)})
        raise
