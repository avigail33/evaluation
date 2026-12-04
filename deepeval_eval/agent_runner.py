"""Runs the real Claude Code agent end-to-end for one question.

For each question it runs `claude -p "<question>" --output-format stream-json --verbose`
inside your agent's project directory, so the agent loads its own CLAUDE.md, .claude/
settings, skills, subagents and MCP servers, and calls its real tools.

Returns an AgentRun with:
  answer      -> the agent's final answer (what the judge grades)
  evidence    -> the text of every tool result the agent saw (used for the grounding check,
                 so evidence is what the tools actually returned, not what the agent claims)
  tool_calls, num_turns, duration_ms, cost_usd, error

Model endpoint: Claude Code reads its normal env vars, e.g.
  ANTHROPIC_BASE_URL + ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN (gateway/proxy), or
  CLAUDE_CODE_USE_BEDROCK=1 / CLAUDE_CODE_USE_VERTEX=1 with that platform's vars.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

# Tools whose output is bookkeeping rather than evidence.
NON_EVIDENCE_TOOLS = {"TodoWrite", "Task", "Agent", "ExitPlanMode"}
MAX_EVIDENCE_CHARS = 8000  # per tool result, keeps judge prompts bounded


@dataclass
class AgentRun:
    answer: str = ""
    evidence: list[str] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    num_turns: int | None = None
    duration_ms: int | None = None
    cost_usd: float | None = None
    error: str | None = None


def _cli(config: dict) -> list[str]:
    """Command used to launch the agent. AGENT_CLI env var overrides config (used for the mock)."""
    cmd = os.environ.get("AGENT_CLI") or config.get("cli", "claude")
    parts = shlex.split(cmd, posix=(os.name != "nt"))
    exe = shutil.which(parts[0]) or parts[0]
    return [exe] + parts[1:]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return json.dumps(content, ensure_ascii=False)


def run_agent(question: str, config: dict) -> AgentRun:
    agent_dir = os.path.expandvars(os.environ.get("AGENT_DIR") or config.get("agent_dir", "."))

    cmd = _cli(config) + ["-p", question, "--output-format", "stream-json", "--verbose"]
    if config.get("max_turns"):
        cmd += ["--max-turns", str(config["max_turns"])]
    if config.get("model"):
        cmd += ["--model", config["model"]]
    if config.get("allowed_tools"):
        cmd += ["--allowedTools", ",".join(config["allowed_tools"])]
    if config.get("permission_mode"):
        cmd += ["--permission-mode", config["permission_mode"]]
    cmd += [str(a) for a in config.get("extra_args", [])]

    timeout = int(config.get("timeout_s", 600))
    try:
        proc = subprocess.run(
            cmd,
            cwd=agent_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return AgentRun(error=f"Agent timed out after {timeout}s")
    except FileNotFoundError as e:
        return AgentRun(error=f"Could not start agent CLI ({cmd[0]}): {e}")

    run, tool_names, result = AgentRun(), {}, None
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = event.get("type")
        content = (event.get("message") or {}).get("content") or []
        if etype == "assistant":
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_names[block.get("id")] = block.get("name")
                    run.tool_calls.append({"name": block.get("name"), "input": block.get("input")})
        elif etype == "user":
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    name = tool_names.get(block.get("tool_use_id"), "tool")
                    if name in NON_EVIDENCE_TOOLS or block.get("is_error"):
                        continue
                    text = _text(block.get("content")).strip()
                    if text:
                        run.evidence.append(f"[{name}] {text[:MAX_EVIDENCE_CHARS]}")
        elif etype == "result":
            result = event

    if result is None:
        run.error = f"Agent produced no result (exit {proc.returncode}). stderr: {proc.stderr[-2000:]}"
        return run
    if result.get("is_error") or result.get("subtype") != "success":
        detail = result.get("result") or result.get("subtype")  # e.g. error_max_turns, auth errors
        run.error = f"Agent run failed: {str(detail)[:2000]}"
        return run

    run.answer = result.get("result", "") or ""
    run.num_turns = result.get("num_turns")
    run.duration_ms = result.get("duration_ms")
    run.cost_usd = result.get("total_cost_usd")
    return run


if __name__ == "__main__":  # manual smoke test: python deepeval_eval/agent_runner.py "your question"
    from dataclasses import asdict

    print(json.dumps(asdict(run_agent(sys.argv[1], {})), indent=2, ensure_ascii=False))
