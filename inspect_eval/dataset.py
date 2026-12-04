"""Load the shared dataset as Inspect samples: data/questions.csv joined to data/ground_truth.csv on `id`.

Inspect can read a single CSV by itself (`csv_dataset`), but not join two files, so this file does the join.
It fails if a question has no ground truth. Override the paths with EVAL_QUESTIONS_CSV / EVAL_GROUND_TRUTH_CSV.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

from inspect_ai.dataset import MemoryDataset, Sample

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = Path(os.environ.get("EVAL_QUESTIONS_CSV", ROOT / "data" / "questions.csv"))
GROUND_TRUTH = Path(os.environ.get("EVAL_GROUND_TRUTH_CSV", ROOT / "data" / "ground_truth.csv"))


def _read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def load_dataset(critical_only: bool = False, ids: str = "") -> MemoryDataset:
    questions = _read(QUESTIONS)
    truth = {row["id"]: row["expected_answer"] for row in _read(GROUND_TRUTH)}

    missing = [q["id"] for q in questions if q["id"] not in truth]
    if missing:
        raise ValueError(f"No ground truth for question ids: {missing}")

    wanted = {i.strip() for i in ids.split(",") if i.strip()}
    samples = []
    for q in questions:
        critical = q.get("critical", "").lower() in ("true", "1", "yes", "y")
        if critical_only and not critical:
            continue
        if wanted and q["id"] not in wanted:
            continue
        samples.append(
            Sample(
                id=q["id"],
                input=q["question"],  # the agent gets the raw question, exactly as a user would type it
                target=truth[q["id"]],
                metadata={"critical": critical, "category": q.get("category", "")},
            )
        )
    if not samples:
        raise ValueError("No questions selected.")
    return MemoryDataset(samples, name="agent-qa")
