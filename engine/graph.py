"""Minimal stateless HTTP MCP client for the upstream Eigenius server."""

import json
import os
import urllib.request

BASE = os.environ.get("EIGENIUS_URL", "http://127.0.0.1:18089")
CORE = "urn:eigenius:core:"
NS = "urn:research:v01:"


def rpc(method, params):
    body = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode()
    req = urllib.request.Request(
        BASE + "/mcp",
        body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as response:
        data = json.load(response)
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["result"]


def call(name, **args):
    result = rpc("tools/call", {"name": "eigenius_" + name, "arguments": args})
    if result.get("isError"):
        raise RuntimeError(result["content"])
    return json.loads(result["content"][0]["text"])


def commit(records):
    r = call("load", json=json.dumps(records, ensure_ascii=False))
    if not r.get("success"):
        raise ValueError(r)
    return r


def schema():
    props = {
        "stage": "string",
        "sha256": "string",
        "payload": "string",
        "parent": "iri",
        "source": "string",
    }
    return [
        {
            "@id": NS + k,
            CORE + "is_a": [CORE + "Property"],
            CORE + "short_name": k,
            CORE + "description": k,
            CORE + "data_type": CORE + t,
        }
        for k, t in props.items()
    ] + [
        {
            "@id": NS + "Record",
            CORE + "is_a": [CORE + "Class"],
            CORE + "short_name": "ResearchRecord",
            CORE + "description": "Content-addressed external research evidence",
            CORE + "requires": [NS + k for k in ("stage", "sha256", "payload")],
        }
    ]


def identity_program(class_iri):
    prefix = "urn:eigenius:program:"
    return {
        "@id": NS + "record_identity",
        CORE + "is_a": [prefix + "Program"],
        prefix + "input_type": class_iri,
        prefix + "output_type": class_iri,
        prefix + "body": {CORE + "is_a": [prefix + "Var"], prefix + "name": "input"},
    }
