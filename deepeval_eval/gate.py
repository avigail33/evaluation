"""CI gate over results/deepeval_results.json.

Fails (exit 1) if any critical test failed, or if the overall pass rate is below --min-pass-rate.
For each failure it prints the question, expected answer, agent answer and the judge's reasons,
and writes the same as Markdown to $GITHUB_STEP_SUMMARY when running in GitHub Actions.

usage: python deepeval_eval/gate.py results/deepeval_results.json --min-pass-rate 0.85
"""
import argparse
import json
import os
import sys


def _reasons(r):
    out = []
    if r.get("error"):
        out.append(f"error: {r['error']}")
    for m in r.get("metrics", []):
        if not m.get("success"):
            score = m.get("score")
            score_s = f"{score:.2f}" if isinstance(score, (int, float)) else "n/a"
            detail = (m.get("error") or m.get("reason") or "").strip()
            out.append(f"{m['name']} (score {score_s}, threshold {m.get('threshold')}): {detail}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="?", default="results/deepeval_results.json")
    ap.add_argument("--min-pass-rate", type=float, default=float(os.environ.get("EVAL_MIN_PASS_RATE", 0.85)))
    args = ap.parse_args()

    with open(args.results, encoding="utf-8") as f:
        rows = json.load(f)["results"]

    failures = [r for r in rows if not r.get("success")]
    critical_failures = [r for r in failures if r.get("critical")]
    pass_rate = (len(rows) - len(failures)) / len(rows) if rows else 0.0

    lines = [f"## Agent eval (DeepEval): {len(rows) - len(failures)}/{len(rows)} passed ({pass_rate:.0%}, threshold {args.min_pass_rate:.0%})", ""]
    for r in failures:
        answer = ((r.get("agent") or {}).get("answer") or "").strip()
        tag = "CRITICAL " if r.get("critical") else ""
        lines += [
            f"### {tag}FAIL {r['id']}",
            f"- **Question:** {r['question']}",
            f"- **Expected:** {r['expected_answer']}",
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
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
