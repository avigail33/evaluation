"""Run every question through the real agent, then score the answers with DeepEval.

usage (from the repo root):
  python deepeval_eval/run_eval.py                 # all questions
  python deepeval_eval/run_eval.py --critical-only # only critical=true questions
  python deepeval_eval/run_eval.py --ids q001,q003

Writes results/deepeval_results.json; gate.py reads it and decides pass/fail.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")  # keep everything internal
os.environ.setdefault("DEEPEVAL_GRPC_LOGGING", "0")
for _stream in (sys.stdout, sys.stderr):  # DeepEval prints emoji; Windows consoles default to cp1252
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from deepeval import evaluate  # noqa: E402
from deepeval.evaluate.configs import AsyncConfig, CacheConfig, DisplayConfig, ErrorConfig  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402

import eval_config  # noqa: E402
from agent_runner import run_agent  # noqa: E402
from dataset import load_cases  # noqa: E402
from metrics import build_metrics  # noqa: E402

NO_EVIDENCE = "NO EVIDENCE: the agent returned no tool output for this answer."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--critical-only", action="store_true")
    ap.add_argument("--ids", help="comma-separated question ids")
    ap.add_argument("--out", default=eval_config.RESULTS_PATH)
    args = ap.parse_args()

    cases = load_cases()
    if args.critical_only:
        cases = [c for c in cases if c.critical]
    if args.ids:
        wanted = set(args.ids.split(","))
        cases = [c for c in cases if c.id in wanted]
    if not cases:
        sys.exit("No questions selected.")

    # 1) Run the agent (full workflow, real tools) for every question.
    print(f"Running agent on {len(cases)} question(s) ...", flush=True)
    with ThreadPoolExecutor(max_workers=eval_config.AGENT_CONCURRENCY) as pool:
        runs = list(pool.map(lambda c: run_agent(c.question, eval_config.AGENT), cases))

    # 2) Build DeepEval test cases. Agent errors are recorded as failures without judging.
    test_cases, records = [], {}
    for case, run in zip(cases, runs):
        records[case.id] = {**asdict(case), "agent": asdict(run), "success": False, "metrics": []}
        if run.error:
            records[case.id]["error"] = run.error
            continue
        test_cases.append(
            LLMTestCase(
                name=case.id,
                input=case.question,
                actual_output=run.answer,
                expected_output=case.expected_answer,
                retrieval_context=run.evidence or [NO_EVIDENCE],
                additional_metadata={"id": case.id, "critical": case.critical, "category": case.category},
            )
        )

    # 3) LLM judge.
    if test_cases:
        print(f"Judging {len(test_cases)} answer(s) ...", flush=True)
        result = evaluate(
            test_cases=test_cases,
            metrics=build_metrics(),
            async_config=AsyncConfig(run_async=True, max_concurrent=eval_config.JUDGE_CONCURRENCY),
            display_config=DisplayConfig(print_results=False, show_indicator=False),
            cache_config=CacheConfig(write_cache=False, use_cache=False),
            error_config=ErrorConfig(ignore_errors=True),  # a judge error fails that metric, not the run
        )
        for tr in result.test_results:
            rec = records[tr.name]
            rec["metrics"] = [
                {
                    "name": m.name,
                    "score": m.score,
                    "threshold": m.threshold,
                    "success": bool(m.success),
                    "reason": m.reason,
                    "error": m.error,
                }
                for m in (tr.metrics_data or [])
            ]
            rec["success"] = bool(tr.success) and all(m["success"] for m in rec["metrics"])

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"results": list(records.values())}, indent=2, ensure_ascii=False), encoding="utf-8")
    passed = sum(r["success"] for r in records.values())
    print(f"{passed}/{len(records)} passed. Results: {out}")


if __name__ == "__main__":
    main()
