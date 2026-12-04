"""Load the shared dataset: data/questions.csv joined to data/ground_truth.csv on `id`.

Both frameworks (promptfoo and DeepEval) read the same two CSVs, so there is one dataset.
Override the paths with EVAL_QUESTIONS_CSV / EVAL_GROUND_TRUTH_CSV.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = Path(os.environ.get("EVAL_QUESTIONS_CSV", ROOT / "data" / "questions.csv"))
GROUND_TRUTH = Path(os.environ.get("EVAL_GROUND_TRUTH_CSV", ROOT / "data" / "ground_truth.csv"))


@dataclass
class Case:
    id: str
    question: str
    expected_answer: str
    critical: bool
    category: str


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def load_cases() -> list[Case]:
    questions = _read(QUESTIONS)
    truth = {row["id"]: row["expected_answer"] for row in _read(GROUND_TRUTH)}

    missing = [q["id"] for q in questions if q["id"] not in truth]
    if missing:
        raise ValueError(f"No ground truth for question ids: {missing}")

    return [
        Case(
            id=q["id"],
            question=q["question"],
            expected_answer=truth[q["id"]],
            critical=q.get("critical", "").lower() in ("true", "1", "yes", "y"),
            category=q.get("category", ""),
        )
        for q in questions
    ]


if __name__ == "__main__":  # quick sanity check: python deepeval_eval/dataset.py
    for c in load_cases():
        print(c.id, c.critical, "|", c.question, "->", c.expected_answer)
