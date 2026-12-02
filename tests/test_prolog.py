import json
import subprocess

import pytest
from engine import proofs
from domains.alloy.verify import law


def status(goal):
    request = {"goal":goal, "proof":proofs.propose(goal,["ordered_field"])}
    response = subprocess.run(
        ["docker","compose","exec","-T","kernel","python3","-I","/opt/proof/adapter.py"],
        input=json.dumps(request),text=True,capture_output=True,check=True)
    return json.loads(response.stdout)["status"]


def test_general_law():
    assert status(law()) == "checked"


@pytest.mark.parametrize("delta,op,expected",[(0,"le","checked"),(0,"lt","invalid_proof"),
                                               (1,"lt","checked"),(-1,"le","invalid_proof")])
def test_large_cross_products(delta,op,expected):
    d = 2**125+1
    goal = proofs.field_goal([],[[op,["rat",d-1,d],["rat",(d-1)*d+delta,d*d]]])
    assert status(goal) == expected
