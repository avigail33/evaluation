# Agent eval (promptfoo)

End-to-end tests for the Claude Code agent. Each question in `data/questions.csv` goes through the **real agent**, using its own CLAUDE.md, tools, MCP servers and model endpoint. An LLM judge then scores the answer against `data/ground_truth.csv` for **correctness**, **completeness** and **relevance**. A separate check tests whether the answer is **grounded** in what the agent's tools actually returned. CI fails if a critical test fails or if the pass rate drops below the threshold.

## Layout

| File | What it is |
|---|---|
| `data/questions.csv` | `id,question,critical,category` |
| `data/ground_truth.csv` | `id,expected_answer`, joined to questions on `id` (the run fails if an id is missing) |
| `promptfooconfig.yaml` | Agent settings, judge model and the evaluation rules (rubrics and thresholds) |
| `extra_checks.json` | Optional extra checks, used only when chosen with `EVAL_EXTRA_CHECKS` |
| `evals/claude_agent_provider.py` | Runs `claude -p` in the agent's directory and returns the answer, with tool outputs as evidence |
| `evals/load_tests.py` | Joins the two CSVs into test cases, and adds the chosen extra checks |
| `evals/gate.py` | CI gate: checks critical tests and the pass rate, and prints the failure report |
| `evals/mocks/` | Fake agent and fake judge, so you can check the harness without an endpoint |
| `.github/workflows/agent-eval.yml` | CI: runs the mock dry run on every PR, then the live eval |

## Setup

```powershell
npm ci
npm install -g @anthropic-ai/claude-code
```

Edit `promptfooconfig.yaml` and set `agent_dir` to your agent's project folder (or set the `AGENT_DIR` env var). Headless runs can't answer permission prompts, so either pre-approve the agent's tools with `allowed_tools` or rely on the agent's `.claude/settings.json`.

**The judge** reaches its model through our internal **LiteLLM**. Fill in the `TODO` values in the `provider` block of `promptfooconfig.yaml`: `id: litellm:<judge model name>`, `apiBaseUrl` and `apiKey`.

**The agent** (Claude Code) uses its own model configuration, the same one it uses when you run `claude` yourself on that machine. Nothing to set here.

## Run

```powershell
npm run eval      # run all questions through the agent and judge them
npm run gate      # exit 1 if a critical test failed or the pass rate is under 85%
npm run view      # open the web UI: question, expected, answer and judge reason side by side
```

To run only the critical tests: `npx promptfoo eval --filter-metadata critical=true`.
To change the threshold: `python evals/gate.py results/results.json --min-pass-rate 0.9`, or set the `EVAL_MIN_PASS_RATE` env var.

To check the harness without the agent or an endpoint:

```powershell
$env:AGENT_CLI = "python evals/mocks/mock_claude.py"; $env:AGENT_DIR = "."
npx promptfoo eval --grader file://evals/mocks/mock_judge.py; python evals/gate.py results/results.json --min-pass-rate 0.75
```

## Quick start: step by step

Open a terminal in this folder. The commands differ between **PowerShell** and **Git Bash**. If your prompt shows `MINGW64`, you're in Git Bash.

### Practice run (fake agent + fake judge: free, no API key, ~5 seconds)

Use this to see how everything works. The fake agent answers q003 wrongly on purpose, so expect **3/4 passed**.

**1. Switch on the fake agent** (only for this terminal window)

Git Bash:
```bash
export AGENT_CLI="python evals/mocks/mock_claude.py" AGENT_DIR="."
```
PowerShell:
```powershell
$env:AGENT_CLI = "python evals/mocks/mock_claude.py"; $env:AGENT_DIR = "."
```

**2. Run the exam with the fake judge** (`--grader` replaces the LiteLLM judge for this run only). Prints a table with PASS/FAIL per question. The terminal may report exit code 100 at the end: that's normal when any question fails.
```bash
npx promptfoo eval --grader file://evals/mocks/mock_judge.py
```

**3. Get the pass/fail decision** (critical questions + 85% pass rate). Lists every failure with the judge's reason.
```bash
python evals/gate.py results/results.json
```
Add `--min-pass-rate 0.75` to use a different pass mark.

**4. Open the results in your browser.** Click any answer to see each check's score and reason. Stop it with Ctrl+C.
```bash
npx promptfoo view
```
If it says `Port 15500 is already in use`, a viewer is already running: open http://localhost:15500 in your browser (it shows the newest results), or stop the other one first.

### Real run (real agent + LiteLLM judge from `promptfooconfig.yaml`)

**1. Clear the fake agent**, or just open a new terminal.

Git Bash:
```bash
unset AGENT_CLI AGENT_DIR
```
PowerShell:
```powershell
Remove-Item Env:AGENT_CLI, Env:AGENT_DIR
```

**2. Point to the agent.** In Git Bash, paths look like `/c/Users/...`, not `C:\Users\...`.

Git Bash:
```bash
export AGENT_DIR="/c/path/to/the/real/agent"
```
PowerShell:
```powershell
$env:AGENT_DIR = "C:\path\to\the\real\agent"
```

**3. Run, decide, view.** These are the same three commands as the practice run, without `--grader`:
```bash
npx promptfoo eval
```
```bash
python evals/gate.py results/results.json
```
```bash
npx promptfoo view
```

### Setting variables: PowerShell vs Git Bash

| | PowerShell | Git Bash |
|---|---|---|
| Set a variable | `$env:NAME = "value"` | `export NAME="value"` (no spaces around `=`) |
| Remove it | `Remove-Item Env:NAME` | `unset NAME` |
| Paths | `C:\Users\...` | `/c/Users/...` |

## How a test passes

A test passes only if all four checks pass:

| Metric | Check | Threshold |
|---|---|---|
| correctness | `llm-rubric`: facts agree with the ground truth, and any contradiction scores 0 | 0.7 |
| completeness | `llm-rubric`: share of ground-truth facts the answer includes | 0.7 |
| relevance | `llm-rubric`: answers the question directly | 0.7 |
| grounding | `context-faithfulness`: share of the answer's statements supported by the tool outputs | 0.8 |

The grounding evidence is the text of the tool results the agent received, taken from Claude Code's `stream-json` output. It is not the agent's own claim about what it used. If an answer had no tool output behind it, its grounding check fails. To turn grounding off for every test, delete the `context-faithfulness` assertion.

**When the pipeline fails:** if any `critical=true` question failed, or if fewer than 85% of questions passed (`EVAL_MIN_PASS_RATE`). Scores are never averaged: one failed check fails its question.

### Extra checks (optional)

Set `EVAL_EXTRA_CHECKS` (template input `extra_checks`) to add checks from [extra_checks.json](extra_checks.json). They run **on top of** the four above, never instead, and apply to every question. Not set = the four default checks only.

```powershell
$env:EVAL_EXTRA_CHECKS = "latency,cost:0.5,used-tools"
```

| Name | Judge? | What it checks | Fails when | Default limit |
|---|---|---|---|---|
| `latency` | no | How long the agent took to answer | Longer than the limit (ms) | 300000 (5 min) |
| `cost` | no | What one answer cost, as reported by Claude Code | More than the limit (USD) | 1.0 |
| `used-tools` | no | Whether the agent looked anything up | It called no tool at all (answered from memory) | — |
| `no-refusal` | no | Whether the agent gave up | The answer contains "I don't know", "I don't have access" or similar | — |
| `factuality` | yes | Whether the answer agrees with the expected answer, adds to it or contradicts it | It contradicts it | — |
| `g-eval` | yes | Correctness again, but the judge reasons step by step first; more consistent scores | Score under the limit (0–1) | 0.7 |
| `context-recall` | yes | Whether the tool outputs contained the expected facts at all. When a question fails, this tells you if the data never reached the agent | Share of expected facts found in the tool outputs is under the limit (0–1) | 0.7 |
| `context-relevance` | yes | Whether the tool outputs were about the question | Share of relevant tool output is under the limit (0–1) | 0.5 |

- `name:value` changes a check's limit, e.g. `latency:60000`. Checks marked — have no limit: they are yes/no checks.
- `cost` is Claude Code's estimate from public token prices (usually cents per answer), not your actual bill. Pick the limit from your real costs, which `npm run view` shows for each answer.
- "Judge? yes" checks cost extra judge calls for every question; "no" checks are free.
- A misspelled or unknown name is skipped: that check does not run, and a warning with the valid names is printed. The other checks still run.
- To add a new check, add an entry to [extra_checks.json](extra_checks.json); no code change is needed.

## Adding tests

Add a row to each CSV with the same `id`. Set `critical=true` on any question that must never regress.
