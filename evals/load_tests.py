"""Build promptfoo test cases by joining questions.csv and ground_truth.csv on `id`.

Referenced from promptfooconfig.yaml as:  tests: file://evals/load_tests.py:generate_tests

Optional extra checks: EVAL_EXTRA_CHECKS="latency,cost:0.5,factuality" adds those checks from
extra_checks.json to every test, on top of the default checks in promptfooconfig.yaml.
"name:value" replaces that check's threshold. Empty or unset = default checks only.
A name that isn't in extra_checks.json is skipped with a warning; the run goes on without it.
"""
import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = Path(os.environ.get("EVAL_QUESTIONS_CSV", ROOT / "data" / "questions.csv"))
GROUND_TRUTH = Path(os.environ.get("EVAL_GROUND_TRUTH_CSV", ROOT / "data" / "ground_truth.csv"))
EXTRA_CHECKS_FILE = ROOT / "extra_checks.json"


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def extra_asserts(spec=None) -> list[dict]:
    """Checks chosen in EVAL_EXTRA_CHECKS, looked up in extra_checks.json (repo root). Unknown names are skipped."""
    spec = os.environ.get("EVAL_EXTRA_CHECKS", "") if spec is None else spec
    items = [i for i in re.split(r"[,;\s]+", spec) if i]
    if not items:
        return []
    with open(EXTRA_CHECKS_FILE, encoding="utf-8") as f:
        catalog = json.load(f)

    asserts, seen = [], set()
    for item in items:
        name, _, threshold = item.partition(":")
        name = name.strip().lower()
        if name not in catalog:
            print(f"WARNING: unknown extra check '{name}' in EVAL_EXTRA_CHECKS was skipped. "
                  f"Available: {', '.join(catalog)}", file=sys.stderr)
            continue
        if name in seen:
            continue
        seen.add(name)
        check = {"metric": name, **catalog[name]["assert"]}
        if threshold:
            if "threshold" not in check:
                raise ValueError(f"Extra check '{name}' has no threshold to set (got '{item}')")
            try:
                check["threshold"] = float(threshold)
            except ValueError:
                raise ValueError(f"Threshold for extra check '{name}' must be a number (got '{threshold}')") from None
        asserts.append(check)
    return asserts


def generate_tests(config=None):
    questions = _read(QUESTIONS)
    truth = {row["id"]: row["expected_answer"] for row in _read(GROUND_TRUTH)}

    missing = [q["id"] for q in questions if q["id"] not in truth]
    if missing:
        raise ValueError(f"No ground truth for question ids: {missing}")

    extras = extra_asserts()  # added on top of defaultTest's checks, never instead of them
    tests = []
    for q in questions:
        critical = q.get("critical", "").lower() in ("true", "1", "yes", "y")
        tests.append(
            {
                "description": f"{q['id']}: {q['question'][:80]}",
                "vars": {
                    "id": q["id"],
                    "question": q["question"],
                    "expected_answer": truth[q["id"]],
                    "query": q["question"],  # name the grounding (context-faithfulness) check expects
                },
                # Metadata values are strings so `--filter-metadata critical=true` works.
                "metadata": {
                    "id": q["id"],
                    "critical": "true" if critical else "false",
                    "category": q.get("category", ""),
                },
                **({"assert": [dict(a) for a in extras]} if extras else {}),
            }
        )
    return tests


if __name__ == "__main__":  # quick sanity check: python evals/load_tests.py
    print("extra checks:", [(a["metric"], a.get("threshold")) for a in extra_asserts()] or "none")
    for t in generate_tests():
        print(t["metadata"]["id"], t["metadata"]["critical"], "|", t["vars"]["question"], "->", t["vars"]["expected_answer"])
