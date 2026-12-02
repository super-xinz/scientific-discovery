import json, os, shutil, subprocess
from pathlib import Path
import pytest
from engine.verify_run import verify
from domains.alloy.verify import check
from domains.alloy.plugin import valid_input

RUN = Path(__file__).resolve().parents[1] / "examples/ni-al-1200k"
PUB = json.loads((RUN / "conclusion.json").read_text())
TRIAL = RUN / PUB["trial"]
RAW = json.loads((TRIAL / "result.json").read_text())


def test_published_claim_passes():
    assert verify(RUN) == []


def test_contradictory_conclusion_is_rejected():
    wrong = dict(PUB["claim"], gamma_prime_fraction=0.45)
    assert verify(RUN, override=wrong) == ["conclusion_contradicts_experiment"]


def test_deleted_experiment_is_rejected(tmp_path):
    copy = tmp_path / "case"
    shutil.copytree(RUN, copy)
    (copy / PUB["trial"] / "result.json").unlink()
    assert verify(copy) == ["missing_or_changed_experiment"]


def test_deleted_baseline_is_rejected(tmp_path):
    copy = tmp_path / "case"
    shutil.copytree(RUN, copy)
    (copy / "baseline/result.json").unlink()
    assert any("differs from committed" in e for e in verify(copy))


def test_local_search_cannot_certify():
    raw = json.loads(sorted((RUN / "curve").glob("point-*.json"))[5].read_text())
    assert raw["certificate"]["level"] == "STABILITY_SEARCHED"
    assert any(
        e["constraint_id"] == "global_certificate"
        for e in check(raw, raw["input"]["x_al"])
    )


def test_native_global_certificate_does_not_imply_target():
    raw = json.loads((RUN / "baseline/result.json").read_text())
    assert raw["certificate"]["level"] == "CERTIFIED_TO_TOLERANCE"
    assert [e["constraint_id"] for e in check(raw, raw["input"]["x_al"])] == [
        "gamma_prime_fraction"
    ]


@pytest.mark.parametrize(
    "value", [True, "1200 K", 1200, -0.1, float("nan"), float("inf")]
)
def test_wrong_input_type_or_range(value):
    assert not valid_input(value)


def test_inverted_lever_is_rejected(tmp_path):
    good = (TRIAL / "Candidate.lean").read_text()
    # Mutate only the definition in the general theorem, retaining its hypotheses and conclusions.
    bad = good.replace("let f := (x - a) / (b - a)", "let f := (b - a) / (x - a)", 1)
    assert good != bad
    p = tmp_path / "Inverted.lean"
    p.write_text(bad)
    r = subprocess.run(
        [os.environ["LEAN"], str(p)], capture_output=True, text=True, timeout=60
    )
    assert r.returncode and "error:" in r.stdout
