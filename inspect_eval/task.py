"""Inspect task: run every question through the real Claude Code agent, then have an LLM judge score it.

usage (from the repo root):
  inspect eval inspect_eval/task.py                              # all questions
  inspect eval inspect_eval/task.py -T critical_only=true        # only critical=true questions
  inspect eval inspect_eval/task.py -T ids=q001,q003
  inspect eval inspect_eval/task.py --model-role grader=anthropic/claude-sonnet-5-5   # different judge

Logs go to results/inspect (INSPECT_LOG_DIR). gate.py reads the newest log and decides pass/fail;
`inspect view --log-dir results/inspect` opens the viewer.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from inspect_ai import Task, task  # noqa: E402

import eval_config  # noqa: E402
import mocks.mock_judge  # noqa: E402,F401  registers the offline "mockjudge" model used by the dry run
from agent import claude_code_agent  # noqa: E402
from dataset import load_dataset  # noqa: E402
from scorers import completeness, correctness, grounding, relevance  # noqa: E402


@task
def agent_qa(critical_only: bool = False, ids: str = "") -> Task:
    return Task(
        dataset=load_dataset(critical_only=critical_only, ids=ids),
        solver=claude_code_agent(**eval_config.AGENT),
        scorer=[correctness(), completeness(), relevance(), grounding()],
        # The agent is run by the solver, not by Inspect's own model, so the task model is "none".
        # The judge is the "grader" model role (scorers.py).
        model="none/none",
        max_samples=eval_config.AGENT_CONCURRENCY,
        fail_on_error=False,  # an error on one question fails that test, not the whole run
    )
