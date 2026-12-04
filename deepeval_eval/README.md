# Agent eval (DeepEval)

The same evaluation as the promptfoo setup in the repo root, built on [DeepEval](https://github.com/confident-ai/deepeval) (Apache-2.0) instead. It reads the same dataset (`../data/questions.csv` + `../data/ground_truth.csv`), runs each question through the **real Claude Code agent** (its own CLAUDE.md, tools, MCP servers and model endpoint), and has an LLM judge score the answer for **correctness**, **completeness** and **relevance**, plus a **grounding** check against what the agent's tools actually returned. CI fails if a critical test fails or the pass rate drops below the threshold.

## Layout

| File | What it is |
|---|---|
| `eval_config.py` | Agent settings, judge model, concurrency, pass-rate threshold |
| `metrics.py` | The evaluation rules: three `GEval` rubrics + `FaithfulnessMetric`, with thresholds |
| `agent_runner.py` | Runs `claude -p` in the agent's directory; returns the answer, tool calls, and tool outputs as evidence |
| `dataset.py` | Joins the two CSVs on `id` (fails if a ground truth is missing) |
| `run_eval.py` | Runs the agent on every question, then scores with `deepeval.evaluate()`; writes `results/deepeval_results.json` |
| `gate.py` | CI gate: checks critical tests and the pass rate, prints the failure report |
| `mocks/mock_judge.py` | Fake judge, so you can check the harness without an endpoint (the fake agent is shared: `../evals/mocks/mock_claude.py`) |
| `../.github/workflows/agent-eval-deepeval.yml` | CI: mock dry run on every PR, then the live eval |

## Setup

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r deepeval_eval/requirements.txt
npm install -g @anthropic-ai/claude-code
```

Edit `eval_config.py` and set `agent_dir` to your agent's project folder (or set the `AGENT_DIR` env var). Headless runs can't answer permission prompts, so either pre-approve the agent's tools with `allowed_tools` or rely on the agent's `.claude/settings.json`.

Point the agent and the judge at your endpoint (the judge is DeepEval's `AnthropicModel`, which uses the Anthropic SDK and so honours `ANTHROPIC_BASE_URL`):

```powershell
$env:ANTHROPIC_BASE_URL = "https://llm-gateway.internal.example"   # your endpoint
$env:ANTHROPIC_API_KEY  = "<key>"
```

Change the judge model with `$env:JUDGE_MODEL = "claude-sonnet-5-5"`.

## Run

All commands run from the repo root.

```powershell
python deepeval_eval/run_eval.py          # run all questions through the agent and judge them
python deepeval_eval/gate.py              # exit 1 if a critical test failed or the pass rate is under 85%
```

- Only the critical tests: `python deepeval_eval/run_eval.py --critical-only`
- Specific questions: `python deepeval_eval/run_eval.py --ids q001,q003`
- Different threshold: `python deepeval_eval/gate.py --min-pass-rate 0.9`, or set `EVAL_MIN_PASS_RATE`.

The full per-test record (question, expected, answer, tool calls, evidence, every metric's score and judge reason) is in `results/deepeval_results.json`. DeepEval is run with telemetry off and nothing is sent to Confident AI.

To check the harness without the agent or an endpoint:

```powershell
$env:AGENT_CLI = "python evals/mocks/mock_claude.py"; $env:AGENT_DIR = "."; $env:JUDGE = "mock"
python deepeval_eval/run_eval.py; python deepeval_eval/gate.py --min-pass-rate 0.75
```

The fake agent answers q003 wrongly on purpose, so expect 3/4 and a failure report for q003.

## How a test passes

A test passes only if all four metrics pass. If the agent itself errors or times out, the test fails with that error and is not judged.

| Metric | DeepEval metric | Check | Threshold |
|---|---|---|---|
| Correctness | `GEval` | Facts agree with the ground truth; any contradiction scores lowest | 0.7 |
| Completeness | `GEval` | Share of ground-truth facts the answer includes | 0.7 |
| Relevance | `GEval` | Answers the question directly | 0.7 |
| Grounding | `FaithfulnessMetric` | Share of the answer's claims supported by the tool outputs | 0.8 |

Grounding uses the text of the tool results the agent received (from Claude Code's `stream-json` output) as `retrieval_context`; it is not the agent's own claim about what it used. If the agent called no tools, the context is a "NO EVIDENCE" placeholder and grounding fails. To turn grounding off, remove `FaithfulnessMetric` from `metrics.py`.

## Adding tests

Add a row to each CSV in `../data/` with the same `id`. Set `critical=true` on any question that must never regress. The promptfoo, DeepEval and Inspect runs all pick it up.

## promptfoo vs this folder

| | promptfoo (repo root) | DeepEval (this folder) |
|---|---|---|
| Language | YAML config + Python provider, Node CLI | Pure Python |
| Rubrics | `llm-rubric` (free-text) | `GEval` (evaluation steps, scored 0-10 then normalised) |
| Grounding | `context-faithfulness` | `FaithfulnessMetric` |
| Report | `promptfoo view` web UI + HTML | Gate report + JSON (optional: Confident AI, not used here) |
