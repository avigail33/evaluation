# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

An end-to-end evaluation kit for **Claude Code agents**, built on promptfoo. It does not contain the agent under test: it runs `claude -p` inside *another* project's folder (`AGENT_DIR`), so that agent loads its own CLAUDE.md, `.claude/` settings and MCP servers. An LLM judge (reached through an internal LiteLLM) then grades each answer against ground truth. The repo is also published as a reusable GitLab CI template that other projects `include`.

Earlier versions also had DeepEval and Inspect AI implementations. Those were removed; `FRAMEWORK-COMPARISON.md` explains why promptfoo was chosen. Don't reintroduce them.

## Commands

```powershell
npm ci                       # installs promptfoo (pinned in package.json)
npm run eval                 # promptfoo eval -> results/results.json + results/report.html
npm run gate                 # python evals/gate.py results/results.json (exit 1 = fail)
npm run view                 # web UI on port 15500
```

- Only the critical tests: `npx promptfoo eval --filter-metadata critical=true`
- One test: `npx promptfoo eval --filter-pattern "q003"` (matches the test description, which starts with the id)
- Threshold: `--min-pass-rate 0.9` on gate.py, or the `EVAL_MIN_PASS_RATE` env var (default 0.85)
- Check the test cases load: `python evals/load_tests.py`
- Run the provider on one question: `python evals/claude_agent_provider.py "question"`

**Offline dry run** (no agent, no endpoint; this is what CI's `harness-dry-run` job runs). The mock answers q003 wrongly on purpose, so the expected result is 3/4 passed:

```powershell
$env:AGENT_CLI = "python evals/mocks/mock_claude.py"; $env:AGENT_DIR = "."
npx promptfoo eval --grader file://evals/mocks/mock_judge.py; python evals/gate.py results/results.json --min-pass-rate 0.75
```

`promptfoo eval` exits non-zero (often 100) whenever any test fails. That's expected: `gate.py` makes the real pass/fail decision, which is why CI runs `promptfoo eval ... || true`.

## Architecture

The pipeline is configured in `promptfooconfig.yaml`:

1. **Tests**: `evals/load_tests.py:generate_tests` joins `data/questions.csv` (`id,question,critical,category`) with `data/ground_truth.csv` (`id,expected_answer`) on `id`, and raises an error if any id has no ground truth. The CSV paths can be overridden with `EVAL_QUESTIONS_CSV` / `EVAL_GROUND_TRUTH_CSV`; the GitLab template relies on this. Metadata values are strings (`critical: "true"`) so `--filter-metadata` and gate.py's critical check work.
2. **Provider**: `evals/claude_agent_provider.py` runs `<cli> -p <question> --output-format stream-json --verbose` with `cwd=AGENT_DIR` and parses the event stream. It returns the final `result` as `output`, and puts the text of every tool result into `metadata.evidence` (skipping bookkeeping tools such as TodoWrite/Task/Agent, and errored results). `AGENT_CLI` / `AGENT_DIR` env vars override the `cli` / `agent_dir` config values.
3. **Assertions** (in `defaultTest`): three `llm-rubric` checks (correctness, completeness, relevance, threshold 0.7) plus `context-faithfulness` (grounding, threshold 0.8). Grounding checks the answer against `metadata.evidence` through `contextTransform`, so an answer with no tool output fails grounding. The `query` var exists only because context-faithfulness requires it. Optional extra checks live in `extra_checks.json` (repo root, next to `promptfooconfig.yaml`); `load_tests.py` adds the ones named in `EVAL_EXTRA_CHECKS` (template input `extra_checks`, `name` or `name:threshold`; unknown names are skipped with a warning) to every test's own `assert`, which promptfoo runs on top of `defaultTest`'s. It's JSON, not YAML, because the CI image has no pip packages. `mock_judge.py` also answers the judge prompts of these extra checks.
4. **Gate**: `evals/gate.py` reads `results/results.json`. It fails if any `critical=true` test failed or if the pass rate is under the threshold, and prints a Markdown report of each failure with the judge's reasons. The GitLab jobs save that report to `results/gate-report.md` as an artifact.

The mocks must stay in step with what they stand in for. `mocks/mock_claude.py` emits the same stream-json event shapes as Claude Code. `mocks/mock_judge.py` recognises promptfoo's llm-rubric prompt (`<Rubric>`, `<Output>`) and context-faithfulness prompts by their text. If you change the rubric format or upgrade promptfoo, re-run the dry run.

## CI

- `.github/workflows/agent-eval.yml` and `.gitlab-ci.yml` are equivalent: a mock dry run, then the live eval against a separately checked-out agent repo (`my-agent`). Keep the two in sync.
- `templates/agent-eval.gitlab-ci.yml` is the shared job other projects include. It clones this kit into `/tmp/agent-eval`, outside the project folder, and **moves** the project's ground-truth CSV out of the project, so the agent under test can't find the answers. Preserve that isolation when you edit the template. User-facing docs for it are in `GITLAB-CI-GUIDE.md`.
- CI sets `IS_SANDBOX=1` because the job runs as root and Claude Code otherwise rejects `bypassPermissions`. In the node image, `PROMPTFOO_PYTHON=python3`.
- The judge's LiteLLM `id`/`apiBaseUrl`/`apiKey` in `promptfooconfig.yaml` are still `TODO` placeholders. The agent uses whatever Claude Code model configuration exists on the machine.
