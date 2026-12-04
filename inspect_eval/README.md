# Agent eval (Inspect AI)

The same evaluation as the promptfoo setup in the repo root and the DeepEval one in [`../deepeval_eval/`](../deepeval_eval/README.md), built on [Inspect AI](https://inspect.aisi.org.uk/) (MIT, from the UK AI Security Institute). It reads the same dataset (`../data/questions.csv` + `../data/ground_truth.csv`), runs each question through the **real Claude Code agent** (its own CLAUDE.md, tools, MCP servers and model endpoint), and has an LLM judge score the answer for **correctness**, **completeness** and **relevance**, plus a **grounding** check against what the agent's tools actually returned. CI fails if a critical test fails or the pass rate drops below the threshold.

## Layout

| File | What it is |
|---|---|
| `task.py` | The Inspect task: dataset + agent + the four scorers. This is what `inspect eval` runs. |
| `eval_config.py` | Agent settings, judge model, concurrency, pass-rate threshold |
| `scorers.py` | The evaluation rules: the four judge prompts and their thresholds |
| `agent.py` | Runs `claude -p` in the agent's directory; stores the answer, tool calls, and tool outputs as evidence |
| `dataset.py` | Joins the two CSVs on `id` (fails if a ground truth is missing) |
| `gate.py` | CI gate: reads the newest Inspect log, checks critical tests and the pass rate, prints the failure report |
| `mocks/mock_judge.py` | Fake judge (`mockjudge/mock`), so you can check the harness without an endpoint (the fake agent is shared: `../evals/mocks/mock_claude.py`) |
| `../.github/workflows/agent-eval-inspect.yml` | CI: mock dry run on every PR, then the live eval |

## Setup

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r inspect_eval/requirements.txt
npm install -g @anthropic-ai/claude-code
```

Edit `eval_config.py` and set `agent_dir` to your agent's project folder (or set the `AGENT_DIR` env var). Headless runs can't answer permission prompts, so either pre-approve the agent's tools with `allowed_tools` or rely on the agent's `.claude/settings.json`.

Point the agent and the judge at your endpoint (Inspect's `anthropic` provider reads the same variables as Claude Code):

```powershell
$env:ANTHROPIC_BASE_URL = "https://llm-gateway.internal.example"   # your endpoint
$env:ANTHROPIC_API_KEY  = "<key>"                                   # or ANTHROPIC_AUTH_TOKEN for a bearer-token gateway
```

The judge can be any model Inspect supports, not only Claude: `$env:JUDGE_MODEL = "openai-api/<name>"` plus that provider's base-URL and key variables for an OpenAI-compatible endpoint.

## Run

All commands run from the repo root.

```powershell
inspect eval inspect_eval/task.py --log-dir results/inspect     # run all questions through the agent and judge them
python inspect_eval/gate.py                                      # exit 1 if a critical test failed or the pass rate is under 85%
inspect view --log-dir results/inspect                           # open the viewer: each question, answer, judge reasons and the agent's tool calls
```

- Only the critical tests: `inspect eval inspect_eval/task.py --log-dir results/inspect -T critical_only=true`
- Specific questions: `-T ids=q001,q003`
- Different judge for one run: `--model-role grader=anthropic/claude-sonnet-5-5`
- Different threshold: `python inspect_eval/gate.py --min-pass-rate 0.9`, or set `EVAL_MIN_PASS_RATE`.
- Same question several times, to see how stable the agent is: `--epochs 3`

To check the harness without the agent or an endpoint:

```powershell
$env:AGENT_CLI = "python evals/mocks/mock_claude.py"; $env:AGENT_DIR = "."; $env:JUDGE_MODEL = "mockjudge/mock"
inspect eval inspect_eval/task.py --log-dir results/inspect; python inspect_eval/gate.py --min-pass-rate 0.75
```

The fake agent answers q003 wrongly on purpose, so expect 3/4 and a failure report for q003.

On Windows, Inspect prints a warning that its "control server failed to start" (`AF_UNIX`). It's harmless: that server is only for steering a run while it's going.

## How a test passes

A test passes only if all four checks pass. If the agent itself errors or times out, the test fails with that error and is not judged.

| Check | Scorer | What the judge checks | Threshold |
|---|---|---|---|
| Correctness | `correctness` | Facts agree with the ground truth; any contradiction scores 0 | 0.7 |
| Completeness | `completeness` | Share of ground-truth facts the answer includes | 0.7 |
| Relevance | `relevance` | Answers the question directly | 0.7 |
| Grounding | `grounding` | Share of the answer's claims supported by the tool outputs | 0.8 |

Grounding uses the text of the tool results the agent received (from Claude Code's `stream-json` output); it is not the agent's own claim about what it used. If the agent called no tools, grounding fails without calling the judge. To turn grounding off, remove `grounding()` from `task.py`.

Inspect has no built-in scorer for "rubric score with a threshold" or for grounding, so all four checks are judge prompts written in `scorers.py`.

## Air-gapped use

Inspect sends no usage data unless you set `INSPECT_TELEMETRY`, and its logs and viewer stay on your machine. You still need an internal pip mirror (or a wheel bundle) to install it, and an npm mirror for Claude Code. For Claude Code itself, set `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`.

## Adding tests

Add a row to each CSV in `../data/` with the same `id`. Set `critical=true` on any question that must never regress. The promptfoo, DeepEval and Inspect runs all pick it up.
