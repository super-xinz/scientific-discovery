"""Exercise the platform submission path with closed, polymorphic EigenTT goals."""
import json
from pathlib import Path
import sys
from engine import proofs as p
from engine.propose import search
from engine.research_loop import dump

def var(name):
    return p.term("Var",name=name)


def pi(name,dom,body):
    return p.term("Pi",name=name,dom=dom,body=body)


def smoke(out):
    out.mkdir(parents=True,exist_ok=True)
    prop = p.term("Sort",level={p.ISA:["urn:eigenius:core:Level-Zero"]})
    a,b = var("A"),var("B")
    goal = pi("A",prop,pi("B",prop,pi("a",a,pi("f",pi("",a,b),b))))
    proof = search(goal)
    checked=p.submit(goal,proof)
    dump(out/"modus-ponens.json",dict(goal=goal,proof=proof,receipt=checked))
    reuse=dict(p.propose(goal,["use",0]),premises=[checked["claim_iri"]])
    dump(out/"verified-premise.json",dict(goal=goal,proof=reuse,receipt=p.submit(goal,reuse)))
    fake="urn:research:unchecked:"+p.uuid.uuid4().hex
    p.g.commit({"@id":fake, p.ISA:["urn:eigenius:justification:Declaration"],p.PROP:goal,
                "urn:eigenius:prov:was_attributed_to":"urn:eigenius:prov:agent:eigenius_core_team"})
    # Bind an ordinary platform class, then a premise about that particular variable.
    typ = p.const("urn:eigenius:core:string")
    eq = p.term("Id",ty=typ,lhs=var("s"),rhs=var("s"))
    goal2 = pi("s",typ,pi("h",eq,eq))
    cert = p.propose(goal2,["intro",["intro",["use",0]]])
    dump(out/"bound-variable.json",dict(goal=goal2,proof=cert,receipt=p.submit(goal2,cert)))
    rows=json.loads((Path(__file__).resolve().parents[1]/"tests/fixtures/patients.json").read_text())
    p.g.commit(rows)
    first,second=[r[p.PROP] for r in rows[-2:]]
    healthy=p.propose(first,["ordered_field"])
    dump(out/"named-individual.json",dict(goal=first,proof=healthy,receipt=p.submit(first,healthy)))
    pred = p.const("urn:eigenius:demo:prolog:Healthy")
    patient = p.const("urn:eigenius:demo:prolog:Patient")
    def healthy_arg(arg):
        return p.term("App",head=pred,arg=arg)
    sigma = p.term("Sig",name="x",dom=patient,body=healthy_arg(var("x")))
    projections = pi("s",sigma,healthy_arg(p.term("Fst",pair=var("s"))))
    document = p.propose(projections,["intro",["project",0]])
    dump(out/"subtype.json",dict(goal=projections,proof=document,receipt=p.submit(projections,document)))
    def relation(iri,a,b):
        curried=p.term("App",head=p.const("urn:eigenius:measurements:"+iri),arg=p.term("LitFloat",value=a))
        return p.term("App",head=curried,arg=p.term("LitFloat",value=b))
    for op,a,b in [("le",-2.0,0.1),("lt",0.1,1.0),("float_ieee_eq",-0.0,0.0)]:
        float_goal=relation(op,a,b)
        document=p.propose(float_goal,["ordered_field"])
        dump(out/("float-"+op+".json"),dict(goal=float_goal,proof=document,receipt=p.submit(float_goal,document)))
    lit=p.term("LitString",value="x")
    annotated=p.term("Ann",expr=lit,typ=typ)
    unsupported=p.term("Id",ty=typ,lhs=annotated,rhs=annotated)
    for name,g,pr in [("unsupported",unsupported,p.propose(unsupported,["refl"])),
                      ("exhausted",goal,p.propose(goal,["x"*65536])),
                      ("forged-premise",goal,dict(p.propose(goal,["use",0]),premises=[fake])),("other-individual",second,healthy),("wrong-target",goal2,proof),("unbound-premise",goal,p.propose(goal,["use",99])),
                      ("missing-evidence",goal,dict(proof,premises=["urn:research:absent"]))]:
        try:
            p.submit(g,pr)
        except ValueError as exc:
            rejection=exc.args[0]
            expected={"unsupported":"unsupported_proposition","exhausted":"budget_exhausted",
                      "forged-premise":"missing_premise","missing-evidence":"missing_premise"}.get(name,"invalid_proof")
            assert rejection.get("status")==expected and rejection["trace_lookup"]["found"] is False, rejection
            dump(out/(name+".json"),rejection)
        else:
            raise AssertionError(name)

if __name__=="__main__":
    smoke(Path(sys.argv[1]))
