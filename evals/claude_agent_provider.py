"""promptfoo provider that runs the real Claude Code agent end-to-end.

For each question it runs `claude -p "<question>" --output-format stream-json --verbose`
inside your agent's project directory, so the agent loads its own CLAUDE.md, .claude/
settings, skills, subagents and MCP servers, and calls its real tools.

It returns:
  output             -> the agent's final answer (what the judge grades)
  metadata.evidence  -> the text of every tool result the agent saw (used for the
                        grounding check, so evidence is what the tools actually returned,
                        not what the agent claims it used)
  metadata.tool_calls, num_turns, duration_ms, cost

Model endpoint: this script does not set any API key. Claude Code reads its own
environment variables, so set them on the machine or as CI secrets, e.g.
  ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN (gateway/proxy), or
  CLAUDE_CODE_USE_BEDROCK=1 / CLAUDE_CODE_USE_VERTEX=1 / CLAUDE_CODE_USE_FOUNDRY=1 with that platform's vars.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys

# Tools whose output is bookkeeping rather than evidence.
NON_EVIDENCE_TOOLS = {"TodoWrite", "Task", "Agent", "ExitPlanMode"}
MAX_EVIDENCE_CHARS = 8000  # per tool result, keeps judge prompts bounded


def _cli(config):
    """Command used to launch the agent. AGENT_CLI env var overrides config (used for the mock)."""
    cmd = os.environ.get("AGENT_CLI") or config.get("cli", "claude")
    parts = shlex.split(cmd, posix=(os.name != "nt"))
    exe = shutil.which(parts[0]) or parts[0]
    return [exe] + parts[1:]


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return json.dumps(content, ensure_ascii=False)


def call_api(prompt, options, context):
    config = (options or {}).get("config", {}) or {}
    agent_dir = os.path.expandvars(os.environ.get("AGENT_DIR") or config.get("agent_dir", "."))

    cmd = _cli(config) + ["-p", prompt, "--output-format", "stream-json", "--verbose"]
    if config.get("max_turns"):
        cmd += ["--max-turns", str(config["max_turns"])]
    if config.get("model"):
        cmd += ["--model", config["model"]]
    if config.get("allowed_tools"):
        cmd += ["--allowedTools", ",".join(config["allowed_tools"])]
    if config.get("permission_mode"):
        cmd += ["--permission-mode", config["permission_mode"]]
    cmd += [str(a) for a in config.get("extra_args", [])]

    try:
        proc = subprocess.run(
            cmd,
            cwd=agent_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=int(config.get("timeout_s", 600)),
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return {"error": f"Agent timed out after {config.get('timeout_s', 600)}s"}
    except FileNotFoundError as e:
        return {"error": f"Could not start agent CLI ({cmd[0]}): {e}"}

    tool_calls, evidence, tool_names, result = [], [], {}, None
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
                    tool_calls.append({"name": block.get("name"), "input": block.get("input")})
        elif etype == "user":
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    name = tool_names.get(block.get("tool_use_id"), "tool")
                    if name in NON_EVIDENCE_TOOLS or block.get("is_error"):
                        continue
                    text = _text(block.get("content")).strip()
                    if text:
                        evidence.append(f"[{name}] {text[:MAX_EVIDENCE_CHARS]}")
        elif etype == "result":
            result = event

    if result is None:
        return {"error": f"Agent produced no result (exit {proc.returncode}). stderr: {proc.stderr[-2000:]}"}
    if result.get("is_error") or result.get("subtype") != "success":
        detail = result.get("result") or result.get("subtype")  # e.g. error_max_turns, auth errors
        return {"error": f"Agent run failed: {str(detail)[:2000]}"}

    return {
        "output": result.get("result", ""),
        "cost": result.get("total_cost_usd"),
        "metadata": {
            "evidence": evidence,
            "tool_calls": tool_calls,
            "num_turns": result.get("num_turns"),
            "duration_ms": result.get("duration_ms"),
        },
    }


if __name__ == "__main__":  # manual smoke test: python evals/claude_agent_provider.py "your question"
    print(json.dumps(call_api(sys.argv[1], {"config": {}}, {}), indent=2, ensure_ascii=False))
