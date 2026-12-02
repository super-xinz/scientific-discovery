"""Translate closed EigenTT goals to a small data language. No proof is consulted as code."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
T = "urn:eigenius:eigentt:Term-"
ISA = "urn:eigenius:core:is_a"
FIELD = "urn:eigenius:prolog:ordered_rational_statement"
DEFINITIONS = json.loads((ROOT/"definitions.json").read_text())
SLOTS = {"One":"", "UnitVal":"", "Refl":"term","Pi": "name dom body", "ConstRef": "iri levels", "Id": "ty lhs rhs",
         "Var": "name", "LitString": "value", "App": "head arg", "Sort": "level",
         "LitInt": "value", "LitBool": "value", "LitFloat": "value",
         "Sig": "name dom body", "Fst": "pair", "Snd": "pair"}


def native(node, scope=()):
    tag, = node[ISA]
    if not tag.startswith(T) or tag[len(T):] not in SLOTS:
        raise ValueError("unsupported native term")
    kind = tag[len(T):]
    args = [node[tag + "-" + key] for key in SLOTS[kind].split()]
    if kind in ("Pi", "Sig"):
        name, domain, body = args
        return [kind.lower(), native(domain, scope), native(body, (name,) + scope)]
    if kind == "Var":
        if not args[0]:
            raise ValueError("empty variable")
        return ["bound", scope.index(args[0])]
    if kind == "ConstRef":
        return ["const", args[0]] if not args[1] else ["const_levels",args[0],json.dumps(args[1],sort_keys=True)]
    if kind in ("One", "UnitVal"):
        return [kind]
    if kind == "Sort":
        return ["sort", json.dumps(args[0], sort_keys=True)]
    if kind.startswith("Lit"):
        return [kind, json.dumps(args[0], ensure_ascii=True)]
    if kind in ("Id", "App", "Fst", "Snd", "Refl"):
        parts = [native(x, scope) for x in args]
        if kind == "App" and parts[0] == ["const", FIELD] and parts[1][0] == "LitString":
            names, relations = json.loads(args[1][T+"LitString-value"])
            if (not isinstance(names,list) or not all(type(v) is str for v in names)
                    or len(set(names)) != len(names) or not isinstance(relations,list) or not relations):
                raise ValueError("malformed ordered field statement")
            return ["field", names, relations]
        if kind == "App" and parts[0][0] == "const" and parts[1][0] == "const":
            body = DEFINITIONS.get(parts[0][1])
            if body and parts[1][1] in body["individuals"]:
                n = body["individuals"][parts[1][1]][body["argument_field"]]
                lo,hi = body["inclusive_range"]
                return ["field",[],[["le",["rat",lo,1],["rat",n,1]],["le",["rat",n,1],["rat",hi,1]]]]
        if kind == "App" and parts[0][0] == "app" and parts[0][1][0] == "const":
            rel = parts[0][1][1]
            ns = "urn:eigenius:measurements:"
            if rel in {ns+x for x in ("ge","gt","le","lt","float_ieee_eq")}:
                a,b = parts[0][2],parts[1]
                if a[0]==b[0]=="LitFloat":
                    x,y = float(a[1]),float(b[1])
                    if not all(map(math.isfinite,(x,y))):
                        raise ValueError("non-finite float")
                    op=rel[len(ns):]
                    if op in ("gt","ge"):
                        x,y=y,x
                    op={"gt":"lt","ge":"le","float_ieee_eq":"eq"}.get(op,op)
                    return ["field",[],[[op,["rat",*x.as_integer_ratio()],["rat",*y.as_integer_ratio()]]]]
        return [kind.lower(), *parts]
    raise ValueError("unsupported native constructor " + kind)


def encode(v):
    if type(v) is list:
        return "[" + ",".join(map(encode,v)) + "]"
    if type(v) is int:
        return str(v)
    if type(v) is str:
        # Untrusted strings use character-code atoms; syntax is entirely generated here.
        return "'" + "".join("\\x%x\\" % ord(c) for c in v) + "'"
    raise ValueError("unsupported data")


def verify(request):
    try:
        term = native(request["goal"])
    except (ValueError, KeyError, TypeError):
        return {"status":"unsupported_proposition"}
    proof = request["proof"]
    if not isinstance(proof, dict) or set(proof) not in ({"goal_sha256", "steps"}, {"goal_sha256", "steps", "premises"}):
        return {"status":"invalid_proof"}
    raw = json.dumps(request["goal"],sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    if proof["goal_sha256"] != hashlib.sha256(raw).hexdigest():
        return {"status":"invalid_proof","detail":"goal mismatch"}
    cmd = shutil.which("swipl")
    try:
        premises = [native(node) for node in request.get("premises", [])]
        data = "request(" + encode(term) + "," + encode(proof["steps"]) + "," + encode(premises) + ")."
        r = subprocess.run([cmd,"-q","-f","none","-s",str(ROOT/"driver.pl")],input=data,text=True,
                           capture_output=True, timeout=5, check=True)
    except subprocess.TimeoutExpired:
        return {"status":"budget_exhausted"}
    except (ValueError,TypeError):
        return {"status":"invalid_proof"}
    status = r.stdout.strip()
    if status not in ("checked","invalid_proof","budget_exhausted"):
        raise RuntimeError(r.stderr)
    identity = hashlib.sha256()
    for f in ("adapter.py","driver.pl","core.pl","definitions.json"):
        identity.update((ROOT/f).read_bytes())
    version = subprocess.check_output([cmd,"--version"],text=True).strip()
    return {"status":status,"checker":version+" sha256:"+identity.hexdigest()}


if __name__ == "__main__":
    print(json.dumps(verify(json.load(sys.stdin))))
