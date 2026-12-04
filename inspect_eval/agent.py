"""Inspect solver that runs the real Claude Code agent end-to-end for one question.

It runs `claude -p "<question>" --output-format stream-json --verbose` inside your agent's
project directory, so the agent loads its own CLAUDE.md, .claude/ settings, skills, subagents
and MCP servers, and calls its real tools. This is the full agent, not a bare model call.

It stores:
  state.output                 -> the agent's final answer (what the judge grades)
  state.metadata["evidence"]   -> the text of every tool result the agent saw (for the grounding
                                  check: what the tools actually returned, not what the agent claims)
  state.metadata["tool_calls"], num_turns, duration_ms, cost_usd
  state.metadata["agent_error"] -> set if the agent failed or timed out; the scorers then fail the
                                   test without calling the judge

Model endpoint: Claude Code reads its normal env vars, e.g. ANTHROPIC_BASE_URL + ANTHROPIC_API_KEY /
ANTHROPIC_AUTH_TOKEN, or CLAUDE_CODE_USE_BEDROCK=1 / CLAUDE_CODE_USE_VERTEX=1.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil

from inspect_ai.log import transcript
from inspect_ai.model import ChatMessageAssistant, ModelOutput
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import subprocess

# Tools whose output is bookkeeping rather than evidence.
NON_EVIDENCE_TOOLS = {"TodoWrite", "Task", "Agent", "ExitPlanMode"}
MAX_EVIDENCE_CHARS = 8000  # per tool result, keeps judge prompts bounded


def _cli(cli: str) -> list[str]:
    """Command used to launch the agent. AGENT_CLI env var overrides (the dry run points this at the mock)."""
    cmd = os.environ.get("AGENT_CLI") or cli
    parts = shlex.split(cmd, posix=(os.name != "nt"))
    return [shutil.which(parts[0]) or parts[0]] + parts[1:]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return json.dumps(content, ensure_ascii=False)


def parse_stream(stdout: str) -> tuple[dict | None, list[dict], list[str]]:
    """Read Claude Code's stream-json output. Returns (final result event, tool calls, evidence)."""
    tool_calls, evidence, tool_names, result = [], [], {}, None
    for line in stdout.splitlines():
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
    return result, tool_calls, evidence


@solver
def claude_code_agent(
    agent_dir: str = "../my-agent",
    cli: str = "claude",
    max_turns: int | None = 30,
    timeout_s: int = 600,
    model: str | None = None,
    allowed_tools: list[str] | None = None,
    permission_mode: str | None = None,
    extra_args: list[str] | None = None,
) -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        cwd = os.path.expandvars(os.environ.get("AGENT_DIR") or agent_dir)
        cmd = _cli(cli) + ["-p", state.input_text, "--output-format", "stream-json", "--verbose"]
        if max_turns:
            cmd += ["--max-turns", str(max_turns)]
        if model:
            cmd += ["--model", model]
        if allowed_tools:
            cmd += ["--allowedTools", ",".join(allowed_tools)]
        if permission_mode:
            cmd += ["--permission-mode", permission_mode]
        cmd += [str(a) for a in (extra_args or [])]

        def fail(message: str) -> TaskState:
            state.metadata["agent_error"] = message
            state.output = ModelOutput.from_content("claude-code", "", error=message)
            transcript().info(message, source="claude-code agent")
            return state

        try:
            proc = await subprocess(cmd, cwd=cwd, timeout=timeout_s)
        except TimeoutError:
            return fail(f"Agent timed out after {timeout_s}s")
        except (FileNotFoundError, NotADirectoryError, OSError) as e:
            return fail(f"Could not start agent CLI ({cmd[0]}) in {cwd}: {e}")

        result, tool_calls, evidence = parse_stream(proc.stdout)
        state.metadata.update({"tool_calls": tool_calls, "evidence": evidence})
        if result is None:
            return fail(f"Agent produced no result (exit {proc.returncode}). stderr: {proc.stderr[-2000:]}")
        if result.get("is_error") or result.get("subtype") != "success":
            detail = result.get("result") or result.get("subtype")  # e.g. error_max_turns, auth errors
            return fail(f"Agent run failed: {str(detail)[:2000]}")

        answer = result.get("result", "") or ""
        state.metadata.update(
            {
                "num_turns": result.get("num_turns"),
                "duration_ms": result.get("duration_ms"),
                "cost_usd": result.get("total_cost_usd"),
            }
        )
        # Show the agent's tool use in the Inspect viewer's transcript.
        transcript().info(
            {"tool_calls": tool_calls, "evidence": evidence, "num_turns": result.get("num_turns")},
            source="claude-code agent",
        )
        state.messages.append(ChatMessageAssistant(content=answer, model="claude-code"))
        state.output = ModelOutput.from_content("claude-code", answer)
        return state

    return solve
