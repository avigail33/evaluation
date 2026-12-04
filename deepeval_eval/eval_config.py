"""Settings for the DeepEval run: the agent under test, the judge, and the gate.

The evaluation rules themselves (rubrics and thresholds) live in metrics.py.
"""
import os

# --- Agent under test -------------------------------------------------------------
AGENT = {
    "agent_dir": "../my-agent",  # agent's project (CLAUDE.md, .claude/, .mcp.json). AGENT_DIR env var overrides.
    "cli": "claude",  # AGENT_CLI env var overrides (the dry run points this at the mock)
    "max_turns": 30,
    "timeout_s": 600,
    # "permission_mode": "dontAsk",                          # headless runs can't answer permission prompts:
    # "allowed_tools": ["Read", "Grep", "mcp__warehouse__*"], # pre-approve the tools the agent needs
    # "model": "claude-opus-5-5",                             # otherwise the agent's own settings decide
}
AGENT_CONCURRENCY = int(os.environ.get("AGENT_CONCURRENCY", 4))  # parallel agent runs

# --- LLM judge ------------------------------------------------------------------
# Uses DeepEval's AnthropicModel, which reads ANTHROPIC_API_KEY and ANTHROPIC_BASE_URL,
# so it can use the same internal endpoint as the agent.
# JUDGE=mock swaps in the offline fake judge (dry runs only).
JUDGE = os.environ.get("JUDGE", "anthropic")
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "claude-opus-5-5")
JUDGE_CONCURRENCY = int(os.environ.get("JUDGE_CONCURRENCY", 8))

# --- Gate -----------------------------------------------------------------------
MIN_PASS_RATE = float(os.environ.get("EVAL_MIN_PASS_RATE", 0.85))
RESULTS_PATH = os.environ.get("DEEPEVAL_RESULTS", "results/deepeval_results.json")
