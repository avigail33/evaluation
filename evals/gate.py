"""CI gate over promptfoo's results.json.

Fails (exit 1) if any critical test failed, or if the overall pass rate is below --min-pass-rate.
For each failure it prints the question, expected answer, agent answer and the judge's reasons,
and writes the same as Markdown to $GITHUB_STEP_SUMMARY when running in GitHub Actions.

usage: python evals/gate.py results/results.json --min-pass-rate 0.85
"""
import argparse
import json
import os
import sys


def _reasons(result):
    grading = result.get("gradingResult") or {}
    parts = grading.get("componentResults") or [grading]
    out = []
    for c in parts:
        if c and not c.get("pass", True):
            metric = (c.get("assertion") or {}).get("metric") or (c.get("assertion") or {}).get("type", "check")
            out.append(f"{metric} (score {c.get('score', 0):.2f}): {c.get('reason', '').strip()}")
    if result.get("error") and not out:
        out.append(f"error: {result['error']}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--min-pass-rate", type=float, default=float(os.environ.get("EVAL_MIN_PASS_RATE", 0.85)))
    args = ap.parse_args()

    with open(args.results, encoding="utf-8") as f:
        rows = json.load(f)["results"]["results"]

    failures = [r for r in rows if not r.get("success")]
    critical_failures = [r for r in failures if ((r.get("testCase") or {}).get("metadata") or {}).get("critical") == "true"]
    pass_rate = (len(rows) - len(failures)) / len(rows) if rows else 0.0

    lines = [f"## Agent eval: {len(rows) - len(failures)}/{len(rows)} passed ({pass_rate:.0%}, threshold {args.min_pass_rate:.0%})", ""]
    for r in failures:
        v = r.get("vars", {})
        meta = (r.get("testCase") or {}).get("metadata") or {}
        answer = ((r.get("response") or {}).get("output") or "").strip()
        tag = "CRITICAL " if meta.get("critical") == "true" else ""
        lines += [
            f"### {tag}FAIL {v.get('id', '')}",
            f"- **Question:** {v.get('question', '')}",
            f"- **Expected:** {v.get('expected_answer', '')}",
            f"- **Agent answer:** {answer or '(none)'}",
            "- **Judge:**",
            *[f"  - {x}" for x in _reasons(r)],
            "",
        ]

    ok = True
    if critical_failures:
        ok = False
        lines.append(f"**Build failed: {len(critical_failures)} critical test(s) failed.**")
    if pass_rate < args.min_pass_rate:
        ok = False
        lines.append(f"**Build failed: pass rate {pass_rate:.0%} is below {args.min_pass_rate:.0%}.**")
    if ok:
        lines.append("Gate passed.")

    report = "\n".join(lines)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
