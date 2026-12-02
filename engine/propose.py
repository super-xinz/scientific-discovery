"""Small untrusted proof search. Only the kernel's check can issue a trace."""
from .proofs import ISA, NS, T, const, propose


def search(goal, budget=128):
    remaining = budget

    def visit(node, assumptions):
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise TimeoutError("proof search budget exhausted")
        for i, known in enumerate(assumptions):
            if node == known:
                return ["use", i]
        kind, = node[ISA]
        if kind == T+"Pi":
            body = visit(node[kind+"-body"], [node[kind+"-dom"], *assumptions])
            return ["intro", body] if body else None
        if kind == T+"Id" and node[kind+"-lhs"] == node[kind+"-rhs"]:
            return ["refl"]
        if kind == T+"App" and node[kind+"-head"] == const(NS+"ordered_rational_statement"):
            return ["ordered_field"]
        for i, known in enumerate(assumptions):
            pi = T+"Pi"
            if known[ISA] == [pi] and known[pi+"-body"] == node:
                arg = visit(known[pi+"-dom"], assumptions)
                if arg:
                    return ["mp", ["use", i], arg]
        return None

    steps = visit(goal, [])
    return propose(goal, steps) if steps else None
