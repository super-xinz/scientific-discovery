"""Submit a closed proposition and a data-only certificate through Eigenius AutoOnLoad."""
import hashlib
import json
import uuid

from . import graph as g

NS = "urn:eigenius:prolog:"
T = "urn:eigenius:eigentt:Term-"
ISA = g.CORE + "is_a"
PROP = "urn:eigenius:eigentt:proposition"


def term(kind, **fields):
    tag = T + kind
    return {ISA:[tag], **{tag+"-"+k:v for k,v in fields.items()}}


def const(iri):
    return term("ConstRef", iri=iri, levels=[])


def field_goal(names, relations):
    literal = term("LitString", value=json.dumps([names,relations],separators=(",",":")))
    return term("App", head=const(NS+"ordered_rational_statement"), arg=literal)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def propose(goal, steps):
    return {"goal_sha256":digest(goal), "steps":steps}


def submit(goal, proof):
    base = "urn:research:proof:" + uuid.uuid4().hex
    claim_id = base + ":claim"
    payload_id = base + ":data"
    proof_id = base + ":proof"
    context = g.commit([
        {"@id":claim_id, ISA:["urn:eigenius:justification:Declaration"], PROP:goal,
         "urn:eigenius:prov:was_attributed_to":"urn:eigenius:prov:agent:eigenius_core_team"},
        {"@id":payload_id, ISA:[NS+"ProofPayload"], NS+"payload_bytes":json.dumps(proof)}])
    trace_id = proof_id + ":verification"
    request = {"@id":proof_id, ISA:[NS+"ProofTerm"],
               NS+"claim_iri":claim_id, NS+"proof_payload":payload_id}
    try:
        result = g.commit(request)
    except (ValueError, RuntimeError) as exc:
        lookup = g.call("inspect", iri=trace_id)
        if lookup.get("found"):
            raise AssertionError("rejected proof emitted a verification trace")
        raw = exc.args[0]
        detail = None
        if isinstance(raw, dict):
            for layer in raw.get("committedLayers", []):
                if layer.get("name") == "verdict_provenance":
                    detail = g.call("inspect",iri=proof_id+":verdict",atLayer=layer["layerId"])
        diagnostic = (detail or {}).get("resource", {}).get("urn:eigenius:institution:diagnostic")
        if diagnostic:
            status = json.loads(diagnostic)["status"]
        else:
            message = str(raw)
            status = next((k for k in ("missing_premise","budget_exhausted","unsupported_proposition",
                                       "invalid_proof") if k in message), "institution_error")
        raise ValueError({"status":status,"kernel":raw,"verdict":detail,
                          "trace_lookup":lookup,"request":request}) from exc
    trace_layer = next(layer["layerId"] for layer in result["committedLayers"]
                       if layer["role"] == "LAYER_ROLE_AUDIT_PROVENANCE")
    trace = g.call("inspect", iri=trace_id, atLayer=trace_layer)
    if not trace.get("found"):
        raise ValueError({"missing_trace":trace_id,"load":result})
    data = trace["resource"]
    if data.get("urn:eigenius:prov:proof_system") != "iso-prolog":
        raise ValueError({"unexpected_trace":data})
    return dict(target_layer=context["layerId"],load=result,trace_layer=trace_layer,trace_iri=trace_id,trace=data,
                claim_iri=claim_id, payload_iri=payload_id)


def replay(goal, proof, receipt):
    layer = receipt["target_layer"]
    claim = g.call("inspect",iri=receipt["claim_iri"],atLayer=layer)
    payload = g.call("inspect",iri=receipt["payload_iri"],atLayer=layer)
    historic = g.call("inspect",iri=receipt["trace_iri"],atLayer=receipt["trace_layer"])
    if (claim.get("resource",{}).get(PROP)!=goal
            or json.loads(payload["resource"][NS+"payload_bytes"])!=proof
            or historic.get("resource")!=receipt["trace"]):
        raise ValueError("historical proof mismatch")
    for iri in proof.get("premises", []):
        old = g.call("inspect",iri=iri,atLayer=layer)
        current = g.call("inspect",iri=iri)
        if not old.get("found") or old.get("resource") != current.get("resource"):
            raise ValueError("premise changed: "+iri)
    fresh = submit(goal,proof)
    key = "urn:eigenius:prov:checker_identity"
    # The new check records a different input layer. Rules, binary version
    # and payload digest must agree with the original check.
    if fresh["trace"][key].split("; layer=")[0] != receipt["trace"][key].split("; layer=")[0]:
        raise ValueError("checker or proof changed")
