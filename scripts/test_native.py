import json, sys, time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "engine"))
import graph as g

o = root / "runs/native"
o.mkdir(parents=True, exist_ok=True)


def save(n, r):
    (o / (n + ".json")).write_text(json.dumps(r, indent=2, ensure_ascii=False))


save("mcp-tools", g.rpc("tools/list", {}))
g.commit(g.schema())
rec = {
    "@id": g.NS + "native_example",
    g.CORE + "is_a": [g.NS + "Record"],
    g.NS + "stage": "native_test",
    g.NS + "sha256": "native_example",
    g.NS + "payload": "demo record",
}
save("mcp-load", g.commit(rec))
save(
    "mcp-query",
    g.call(
        "query",
        eigenql='MATCH "urn:research:v01:Record"(?r) {} RETURN [] { record: ?r }',
    ),
)
for name, prog in [
    ("invalid", g.identity_program(g.NS + "MissingType")),
    ("corrected", g.identity_program(g.NS + "Record")),
]:
    res = g.call("validate_program", json=json.dumps(prog))
    save("program-" + name, res)
    assert bool(res.get("valid")) == (name == "corrected"), res
r = g.call("run_program", programJson=json.dumps(prog), inputJson=json.dumps(rec))
save("program-trace", r)
assert r.get("success") and r.get("traceIri"), r
wrong = {
    "@id": g.NS + "bad_type",
    g.CORE + "is_a": ["urn:research:alloy:Calculation"],
    "urn:research:alloy:temperature_k": "1200 K",
    "urn:research:alloy:x_al": 0.2,
    "urn:research:alloy:source_digest": "test",
}
r = g.call("load", json=json.dumps(wrong))
save("type-error", r)
assert not r.get("success")
r = g.call(
    "formalize_document", sourceText="Nickel is a metal.", docId="native_science_demo"
)
save("formalize-submit", r)
for i in range(15):
    status = g.call("get_task_status", taskId=r["taskId"])
    save("formalize-status", status)
    if "fail" in str(status).lower() or "complete" in str(status).lower():
        break
    time.sleep(1)
