"""Exercise the platform submission path with closed, polymorphic EigenTT goals."""
import json
from pathlib import Path
import sys
from engine import proofs as p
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
    proof = p.propose(goal,["intro",["intro",["intro",["intro",["mp",["use",0],["use",1]]]]]])
    dump(out/"modus-ponens.json",dict(goal=goal,proof=proof,receipt=p.submit(goal,proof)))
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
    for name,g,pr in [("other-individual",second,healthy),("wrong-target",goal2,proof),("unbound-premise",goal,p.propose(goal,["use",99])),
                      ("missing-evidence",goal,dict(proof,premises=["urn:research:absent"]))]:
        try:
            p.submit(g,pr)
        except ValueError as exc:
            dump(out/(name+".json"),exc.args[0])
        else:
            raise AssertionError(name)

if __name__=="__main__":
    smoke(Path(sys.argv[1]))
