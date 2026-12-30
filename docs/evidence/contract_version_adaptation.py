"""Translate real intake documents between two published versions of the Autonomy intake contract.

Usage: python docs/evidence/contract_version_adaptation.py --autonomy CHECKOUT --planfile CHECKOUT --result FILE
Everything is read from fixed Git commits. No ticket store, network or permission is used.
"""

import argparse
import collections
import copy
import json
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "proto"))
from apifit.compat_gate import evaluate_compat_gate
from apifit.mapping import Incompatible, strict_json_equal, verify_round_trip

OLD, NEW = "25f729512fe3b0998735a69f5346681700b0b972", "6322818db1dbdfc871f61b9a73f23c10e2deddc6"
CASES = "34210bf01ee817d6208b9fba6d043e52a58ed1e8"
LEGACY = {"ticketId": "ticket_id", "successCriteria": "acceptanceCriteria"}


def read(checkout, revision, path):
    return json.loads(subprocess.check_output(["git", "-C", str(checkout), "show", f"{revision}:{path}"]))


def adapt(document, source, target):
    try:
        answer = verify_round_trip(document, source, target)
    except Incompatible as error:
        return "held", str(error), None
    same = strict_json_equal(answer["mapped"], document)
    return ("same" if same else "renamed"), answer["forwardFields"], answer["mapped"]


def direction(documents, source, target):
    counts, held = collections.Counter(), collections.defaultdict(list)
    for name, document in documents:
        given = Draft202012Validator(source).is_valid(document)
        wanted = Draft202012Validator(target).is_valid(document)
        result, why, _mapped = adapt(document, source, target)
        kind = "invalid_in_source" if not given else "valid_in_both" if wanted else "valid_only_in_source"
        counts[f"{kind}: {result}"] += 1
        if result == "held" and given:
            held[why].append(name)
    return {"documents": dict(sorted(counts.items())), "held_although_valid_in_source": dict(sorted(held.items()))}


def legacy(documents, old, new):
    """The same documents with the names that producers used before, declared with x-apifit-key."""
    source, counts = copy.deepcopy(old), collections.Counter()
    for name, before in LEGACY.items():
        source["properties"][before] = {**source["properties"].pop(name), "x-apifit-key": name}
        source["required"] = [before if x == name else x for x in source["required"]]
    for _name, document in documents:
        if Draft202012Validator(old).is_valid(document):
            result, _why, mapped = adapt({LEGACY.get(k, k): v for k, v in document.items()}, source, new)
            right = result == "renamed" and strict_json_equal(mapped, document)
            counts["equal to the current document" if right else result] += 1
    both = {**documents[0][1], "ticket_id": "PLF-2"}
    return {"documents": dict(counts), "old_and_new_name_together": adapt(both, source, new)[:2]}


def gate(old, new):
    def bundle(revision, schema):
        fields = {}
        for name, node in schema["properties"].items():
            fields[name] = {"type": node.get("type") or ("string" if "enum" in node else None), "required": name in schema["required"]}
        return {"repository": "wellmanifest/autonomy", "revision": revision, "contracts": {"intake": {"fields": fields}}}

    answer = evaluate_compat_gate(bundle(OLD, old), bundle(NEW, new))
    found = [{k: d[k] for k in ("aspect", "kind", "material")} for d in answer["matrix"][0]["differences"]]
    return {"decision": answer["gate_decision"], "grants_authority": answer["grants_authority"], "differences": found}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("autonomy", "planfile", "result"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    old, new = (read(args.autonomy, r, "schemas/autonomous-ticket-intake.schema.json") for r in (OLD, NEW))
    cases = read(args.planfile, CASES, "tests/fixtures/autonomy_intake_cases.json")["cases"]
    documents = [(c["name"], c["document"]) for c in cases]
    result = {
        "schema": "semcod.apifit/contract-version-adaptation/v1",
        "sources": {"old_contract": OLD, "new_contract": NEW, "documents": CASES},
        "documents": len(documents),
        "old_to_new": direction(documents, old, new),
        "new_to_old": direction(documents, new, old),
        "legacy_names": legacy(documents, old, new),
        "gate_old_to_new": gate(old, new),
    }
    args.result.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
