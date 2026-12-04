"""Build promptfoo test cases by joining questions.csv and ground_truth.csv on `id`.

Referenced from promptfooconfig.yaml as:  tests: file://evals/load_tests.py:generate_tests
"""
import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = Path(os.environ.get("EVAL_QUESTIONS_CSV", ROOT / "data" / "questions.csv"))
GROUND_TRUTH = Path(os.environ.get("EVAL_GROUND_TRUTH_CSV", ROOT / "data" / "ground_truth.csv"))


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def generate_tests(config=None):
    questions = _read(QUESTIONS)
    truth = {row["id"]: row["expected_answer"] for row in _read(GROUND_TRUTH)}

    missing = [q["id"] for q in questions if q["id"] not in truth]
    if missing:
        raise ValueError(f"No ground truth for question ids: {missing}")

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
            }
        )
    return tests


if __name__ == "__main__":  # quick sanity check: python evals/load_tests.py
    for t in generate_tests():
        print(t["metadata"]["id"], t["metadata"]["critical"], "|", t["vars"]["question"], "->", t["vars"]["expected_answer"])
