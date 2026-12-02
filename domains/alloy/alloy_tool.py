"""One atom-mole of Al + Ni. Every supported TDB phase participates in both solves."""

import json
import hashlib
import math
from pathlib import Path
from dataclasses import asdict
from importlib.metadata import version
from discopt.calphad import databases, equilibrium
from discopt.calphad.models.partitioned import PartitionedPhase
from discopt.calphad.equilibrium.common import R_GAS
from pycalphad import Database, equilibrium as reference_equilibrium, variables as v

ROOT = Path(__file__).parent
POLICY = json.loads((ROOT / "policy.json").read_text())


def certificate_payload(certificate):
    """Encode unbounded or unavailable numeric bounds as explicit JSON strings."""
    raw = asdict(certificate)
    raw.update(
        level=certificate.level.name,
        eps_J_per_mol=certificate.eps_J_per_mol,
        gap_bound_J=certificate.gap_bound_J,
    )
    return json.loads(json.dumps(raw), parse_constant=str)


def classify(name, order):
    if name == "FCC_A1":
        return "gamma"
    if name == "FCC_L12":
        return "gamma_prime" if order > POLICY["order_threshold"] else "gamma"
    return name


def reference(dbpath, models, x, t, pressure):
    db = Database(str(dbpath))
    eq = reference_equilibrium(
        db,
        ["AL", "NI", "VA"],
        sorted(models),
        {v.X("AL"): x, v.T: t, v.P: pressure, v.N: 1},
    )
    sets = []
    for vertex in range(eq.sizes["vertex"]):
        row = eq.isel(vertex=vertex)
        name = str(row.Phase.item())
        if not name:  # unused xarray vertex
            continue
        x_al = float(row.X.sel(component="AL").item())
        y = row.Y.values.ravel()
        sublattices = []
        pos = 0
        for constituents in db.phases[name].constituents:
            species = sorted(
                s.name for s in constituents if s.name in ("AL", "NI", "VA")
            )
            sublattices.append(
                dict(zip(species, map(float, y[pos : pos + len(species)])))
            )
            pos += len(species)
        order = (
            max(abs(s["AL"] - x_al) for s in sublattices if "AL" in s)
            if name == "FCC_L12"
            else 0.0
        )
        sets.append(
            dict(
                name=name,
                phase=classify(name, order),
                x_al=x_al,
                fraction=float(row.NP.item()),
                order=order,
                sites=sublattices,
            )
        )
    return {"sets": sets, "gibbs_J_per_mol_atoms": float(eq.GM.item())}


def calculate(x, certify=True):
    if type(x) not in (int, float) or not math.isfinite(x) or not 0 < x < 1:
        raise ValueError(
            "x_al must be a finite atomic mole fraction strictly between 0 and 1"
        )
    p = POLICY
    dbpath = Path(databases.fetch(p["database"]))
    digest = hashlib.sha256(dbpath.read_bytes()).hexdigest()
    if digest != p["database_sha256"]:
        raise ValueError("database hash mismatch")
    db = databases.load(p["database"])
    els = tuple(p["system"])
    applicable = db.applicability(els)
    models = db.phase_models(els)
    if sorted(models) != p["phases"] or any(s != "ok" for s in applicable.values()):
        raise ValueError(f"incomplete phase coverage: {applicable}")
    t = p["temperature_k"]
    if db.pressure != p["pressure_pa"]:
        raise ValueError("TDB evaluation pressure mismatch")
    result = equilibrium(list(models.values()), x=x, T=t, certify="none")
    cert = result.certify(eps=p["eps_RT"]) if certify else result.certificate
    sets = []
    for cs in result.composition_sets:
        name = cs.phase.name
        order = (
            cs.phase.degree_of_order(cs.y)
            if isinstance(cs.phase, PartitionedPhase)
            else 0.0
        )
        sites = (
            cs.phase.site_fractions(cs.y)
            if hasattr(cs.phase, "site_fractions")
            else None
        )
        sets.append(
            dict(
                name=name,
                phase=classify(name, order),
                order=float(order),
                x_al=float(cs.x[0]),
                formula_moles=cs.amount,
                atoms_per_formula=cs.atoms,
                fraction=float(cs.amount * cs.atoms / sum(result.b)),
                sites=sites,
            )
        )
    return dict(
        input=dict(
            system=els,
            temperature_k=t,
            pressure_pa=db.pressure,
            x_al=x,
            x_ni=1 - x,
            database=p["database"],
            certify=certify,
        ),
        database_sha256=digest,
        considered=sorted(models),
        applicability=applicable,
        versions={
            k: version(k)
            for k in ["discopt", "discopt-calphad", "pycalphad", "pounce-solver"]
        },
        sets=sets,
        gibbs_J_per_mol_atoms=result.G * R_GAS * t / sum(result.b),
        mu_over_RT=result.mu.tolist(),
        iterations=result.n_iterations,
        certificate=certificate_payload(cert),
        cross_validation=reference(dbpath, models, x, t, db.pressure),
    )


def parse_request(request):
    required = {"system", "temperature_k", "composition", "database", "certify"}
    if not isinstance(request, dict) or not required <= request.keys():
        raise ValueError("required fields: " + ", ".join(sorted(required)))
    if request.keys() - (required | {"pressure_pa"}):
        raise ValueError("unexpected input fields")
    system = request["system"]
    if not isinstance(system, list) or sorted(system) != sorted(POLICY["system"]):
        raise ValueError("system must contain AL and NI exactly once")
    for field in ("database", "temperature_k", "pressure_pa"):
        if request.get(field, POLICY[field]) != POLICY[field]:
            raise ValueError(f"{field} conflicts with fixed study policy")
    composition = request["composition"]
    if not isinstance(composition, dict) or set(composition) != set(system):
        raise ValueError("composition must contain an atomic mole fraction for each element")
    if not all(type(x) in (int, float) and 0 < x < 1 for x in composition.values()):
        raise ValueError("atomic mole fractions must be finite and strictly between 0 and 1")
    if not math.isclose(sum(composition.values()), 1.0, rel_tol=0, abs_tol=1e-12):
        raise ValueError("atomic mole fractions must sum to one")
    if type(request["certify"]) is not bool:
        raise ValueError("certify must be a boolean")
    return composition["AL"], request["certify"]


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser()
    parser.add_argument("x_al", type=float, nargs="?")
    parser.add_argument("--json", action="store_true", help="read a structured request from stdin")
    parser.add_argument(
        "--local", action="store_true", help="local stability search for a curve point"
    )
    args = parser.parse_args()
    if args.json:
        if args.x_al is not None or args.local:
            parser.error("--json takes its complete input from stdin")
        try:
            x, certify = parse_request(json.load(sys.stdin))
        except (TypeError, ValueError) as exc:
            parser.error(str(exc))
    else:
        if args.x_al is None:
            parser.error("provide x_al or --json")
        x, certify = args.x_al, not args.local
    print(json.dumps(calculate(x, certify), allow_nan=False, indent=2))
