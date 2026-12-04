"""Settings for the Inspect run: the agent under test and the judge.

The evaluation rules themselves (rubrics and thresholds) live in scorers.py.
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
AGENT_CONCURRENCY = int(os.environ.get("AGENT_CONCURRENCY", 4))  # questions run in parallel

# --- LLM judge ------------------------------------------------------------------
# Inspect's anthropic provider reads ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN) and ANTHROPIC_BASE_URL,
# so the judge can use the same internal endpoint as the agent. Any Inspect model works here,
# e.g. "openai-api/<name>" for an OpenAI-compatible endpoint. "--model-role grader=..." overrides it.
# The dry run uses "mockjudge/mock" (offline fake judge, see mocks/mock_judge.py).
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "anthropic/claude-opus-5-5")

# --- Gate -----------------------------------------------------------------------
MIN_PASS_RATE = float(os.environ.get("EVAL_MIN_PASS_RATE", 0.85))
LOG_DIR = os.environ.get("INSPECT_LOG_DIR", "results/inspect")
