"""CI gate over an Inspect eval log.

Fails (exit 1) if any critical test failed, the overall pass rate is below --min-pass-rate,
or the run itself did not finish. For each failure it prints the question, expected answer,
agent answer and the judge's reasons, and writes the same as Markdown to $GITHUB_STEP_SUMMARY
when running in GitHub Actions.

usage: python inspect_eval/gate.py [LOG_FILE] --min-pass-rate 0.85
       (no LOG_FILE: the newest log in results/inspect)
"""
import argparse
import os
import sys
from pathlib import Path

from inspect_ai.log import list_eval_logs, read_eval_log

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_config import LOG_DIR, MIN_PASS_RATE  # noqa: E402
from scorers import THRESHOLDS  # noqa: E402


def _newest_log(log_dir):
    logs = list_eval_logs(log_dir)  # newest first
    if not logs:
        sys.exit(f"No Inspect logs found in {log_dir}. Run the eval first.")
    return logs[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log", nargs="?")
    ap.add_argument("--min-pass-rate", type=float, default=MIN_PASS_RATE)
    args = ap.parse_args()

    log = read_eval_log(args.log or _newest_log(LOG_DIR))
    samples = log.samples or []

    rows = []
    for s in samples:
        reasons = []
        if s.error:
            reasons.append(f"error: {s.error.message}")
        agent_error = (s.metadata or {}).get("agent_error")
        if agent_error:  # the agent itself failed; the checks were not judged
            rows.append({"sample": s, "passed": False, "reasons": reasons + [f"agent failed, not judged: {agent_error}"]})
            continue
        scores = s.scores or {}
        for name in THRESHOLDS:
            sc = scores.get(name)
            if sc is None:
                if not s.error:
                    reasons.append(f"{name}: no score recorded")
                continue
            if not (sc.metadata or {}).get("passed"):
                reasons.append(f"{name} (score {float(sc.value):.2f}, threshold {THRESHOLDS[name]}): {sc.explanation or ''}".strip())
        rows.append({"sample": s, "passed": not reasons, "reasons": reasons})

    failures = [r for r in rows if not r["passed"]]
    critical_failures = [r for r in failures if (r["sample"].metadata or {}).get("critical")]
    pass_rate = (len(rows) - len(failures)) / len(rows) if rows else 0.0

    lines = [f"## Agent eval (Inspect): {len(rows) - len(failures)}/{len(rows)} passed ({pass_rate:.0%}, threshold {args.min_pass_rate:.0%})", ""]
    for r in failures:
        s = r["sample"]
        answer = (s.output.completion if s.output else "").strip()
        tag = "CRITICAL " if (s.metadata or {}).get("critical") else ""
        target = s.target if isinstance(s.target, str) else ", ".join(s.target)
        lines += [
            f"### {tag}FAIL {s.id}",
            f"- **Question:** {s.input if isinstance(s.input, str) else s.input[-1].text}",
            f"- **Expected:** {target}",
            f"- **Agent answer:** {answer or '(none)'}",
            "- **Judge:**",
            *[f"  - {x}" for x in r["reasons"]],
            "",
        ]

    ok = True
    if log.status != "success":
        ok = False
        lines.append(f"**Build failed: the eval run ended with status '{log.status}'.**")
    if not rows:
        ok = False
        lines.append("**Build failed: the log has no test results.**")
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
