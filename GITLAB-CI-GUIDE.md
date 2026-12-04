# Testing your AI agent in GitLab CI

This repo is a shared **exam kit** for Claude Code agents. Add a few lines to your project, write some questions with their correct answers, and every merge request in your project will automatically:

1. ask your agent each question (using your agent's own `CLAUDE.md`, tools and MCP servers),
2. have an AI judge grade each answer for **correctness**, **completeness**, **relevance** and **grounding** (did the answer come from what the tools actually returned, or was it made up),
3. show ✅ or ❌ on the merge request, with a downloadable report explaining every failure.

You do **not** copy any code from this repo. Your project keeps only its questions and one `include`.

> Throughout this guide, `your-group/agent-eval` stands for this repo's path in GitLab. Replace it with the real path.

---

## What your project needs

- It is a **Claude Code agent**: a folder with its `CLAUDE.md`, and usually `.claude/settings.json` and `.mcp.json` (the connections to its data and tools).
- It is in **GitLab**, in a place where pipelines can run.

You **don't** need your own API key (see Step 3).

---

## Setup: 5 steps

### Step 1: Write your questions and answers

Create a folder `eval-data/` in the root of your project with two files.

**`eval-data/questions.csv`**: the questions

```csv
id,question,critical,category
q001,What was total revenue in Q3 2026?,true,finance
q002,Which region had the most new customers in October 2026?,false,sales
```

| Column | Meaning |
|---|---|
| `id` | Any unique name, e.g. `q001` |
| `question` | Exactly what a user would type to the agent |
| `critical` | `true` = this question must **never** fail; one failure fails the whole pipeline. `false` = it only counts toward the pass rate |
| `category` | Optional label for grouping in the report (finance, sales, ...) |

**`eval-data/ground_truth.csv`**: the correct answers, matched by `id`

```csv
id,expected_answer
q001,Total revenue in Q3 2026 was $4.2M.
q002,EMEA had the most new customers in October 2026 (312).
```

Tips for good questions:
- **Every question needs an answer** with the same `id`, or the run stops with `No ground truth for question ids`.
- **Write the facts you care about** into the expected answer: numbers, names, dates. The judge checks that every one of them is in the agent's answer.
- **Use questions whose answers don't change**, e.g. "Q3 2026 revenue", not "revenue this month". Otherwise the test breaks when the data changes.
- **Pick questions that need the agent's tools.** The grounding check fails any answer that wasn't backed by tool output.
- If a cell contains a comma, put it in double quotes: `"Widget Pro, Widget Mini and Gadget X"`.

### Step 2: Add the job to your `.gitlab-ci.yml`

Add this to your project's `.gitlab-ci.yml` (create the file in the project root if you don't have one):

```yaml
include:
  - project: your-group/agent-eval
    ref: main
    file: templates/agent-eval.gitlab-ci.yml
```

What each line means:

| Line | Meaning |
|---|---|
| `project:` | **The path of this repo in GitLab, not a web address.** It's the part of the address after the domain, with no `https://`, no domain and no `.git`. If this repo's address in your browser is `https://gitlab.company.com/your-group/agent-eval`, write `your-group/agent-eval`. Works when your project is on the same GitLab server |
| `ref:` | Which version of the kit to use. `main` = the latest version (see "Versions" below) |
| `file:` | Which file in this repo to include. Always `templates/agent-eval.gitlab-ci.yml`, the shared job. (This repo's own `.gitlab-ci.yml` is for testing the kit itself; don't include that one) |

That's all. A job called **`agent-eval`** now runs on every merge request, on pushes to your main branch, and when you click **Build → Pipelines → Run pipeline**.

**Already have an `include:` section?** Add the `- project: ...` item to it. Don't create a second `include:`.

**Your file defines its own `stages:` without `test`?** Either add `test` to your stages, or tell the job which stage to use (see the settings below):

```yaml
    inputs:
      stage: verify
```

### Step 3: Model access (nothing to set)

**You don't add any CI/CD variables.**

- **Your agent** (Claude Code) uses the model configuration that's already set up for Claude Code on the runner, the same way `claude` works for you there. The kit doesn't change it.
- **The judge** reaches its model through the company **LiteLLM**. Its address, key and model name are set once, by the kit owner, in this repo's `promptfooconfig.yaml` (see [For the kit owner](#for-the-kit-owner-litellm-settings)). Every project is graded by the same judge, so results are comparable across teams.

### Step 4: Get access to the kit

Your pipeline downloads this kit while it runs, and GitLab only allows that if this repo trusts your project.

**Ask the owner of `your-group/agent-eval`** to add your project (or your whole group) under:
**this repo → Settings → CI/CD → Job token permissions → Add group or project**

Without this, the job fails at the first step with `HTTP Basic: Access denied`, `403` or `repository not found`.

### Step 5: Check the runner

The job runs on a **runner**, a machine that executes GitLab jobs. **The kit already picks the runner for you.** The template sends the job to the shared runner chosen for agent evals, which can reach the model endpoint and company systems. Usually there's nothing to do here.

Check that your project may use that runner: **Settings → CI/CD → Runners**. It should be listed, usually as a group runner. If the job stays **pending** with *"This job is stuck because the project doesn't have any runners online assigned to it"*, ask your GitLab admin to make the runner available to your project.

**Need a different runner?** For example, because your agent's tools are only reachable from your team's own runner. Override the tag with the `runner_tags` input:

```yaml
    inputs:
      runner_tags: ["my-team-runner"]
```

Whichever runner is used must be able to reach the **model endpoint** (Anthropic, or your gateway / LiteLLM) **and whatever your agent's tools connect to** (databases, internal APIs, MCP servers).

---

## Viewing the results

There are three ways, from quickest to most detailed. Ways 1 and 2 need nothing installed.

| Way | What you need | What you get |
|---|---|---|
| 1. Job log | Nothing, just a click | Score + every failure with the judge's reason |
| 2. `report.html` | Nothing, download and double-click | Every question side by side, in your browser |
| 3. Interactive viewer | Node.js on your computer | Everything: filters, charts, click into each check and the agent's tool calls |

### Way 1: the job log

Open the merge request → **Pipelines** → click the **`agent-eval`** job. The end of the log shows the score and every failure:

```
## Agent eval: 3/4 passed (75%, threshold 85%)

### FAIL q003
- Question: How many open support tickets are tagged 'billing'?
- Expected: There are 17 open support tickets tagged 'billing'.
- Agent answer: There are 12 open billing tickets.
- Judge:
  - correctness (score 0.00): The answer says 12; the ground truth says 17.

Build failed: pass rate 75% is below 85%.
```

### Way 2: `report.html` in your browser

1. On the job page, on the right: **Job artifacts → Download**. You get a zip.
2. Unzip it. Inside `agent-eval-results/`:

   | File | What it is |
   |---|---|
   | `report.html` | **Double-click it to open it in your browser.** Every question, the expected answer, the agent's answer, pass/fail and the judge's reasons |
   | `gate-report.md` | The same summary as the job log |
   | `results.json` | All the raw data (used by Way 3) |

`report.html` is a single self-contained file. It works offline, with nothing to install.

Artifacts are kept for **30 days**, and they're saved **even when the job fails**.

### Way 3: the full interactive viewer

The richest view: filter to failures only, charts, and click any answer to see each check's score and reason, plus which tools the agent called and what they returned.

You need **Node.js 22.22.2 or newer** and **promptfoo 0.127.0** on your computer. You don't need this repo. In our air-gapped network, install promptfoo once from the internal npm mirror (ask IT for its address if npm isn't already set up for it):

```bash
npm install -g promptfoo@0.127.0
```

1. Download and unzip the artifacts (as in Way 2).
2. Open a terminal in the unzipped folder and load the results:
   ```bash
   promptfoo import agent-eval-results/results.json
   ```
3. Open the viewer:
   ```bash
   promptfoo view
   ```
   Your browser opens at http://localhost:15500. Stop the viewer with **Ctrl+C** in the terminal.

The viewer remembers every run you've imported, so you can compare runs over time. Use the eval picker at the top of the page.

### When does the job fail?

A question **passes** only if it passes all four checks:

| Check | Question the judge answers | Pass mark |
|---|---|---|
| correctness | Do the facts agree with the expected answer? Any contradiction scores 0 | 0.7 |
| completeness | Does it include every fact in the expected answer? | 0.7 |
| relevance | Does it answer the question directly? | 0.7 |
| grounding | Is every statement backed by what the agent's tools returned? | 0.8 |

The **job fails** if **any `critical=true` question failed**, or if **fewer than 85%** of questions passed.

---

## Settings you can change

Add `inputs:` under your `include` item. Leave out any you don't need.

```yaml
include:
  - project: your-group/agent-eval
    ref: main
    file: templates/agent-eval.gitlab-ci.yml
    inputs:
      min_pass_rate: "0.9"
      questions_csv: tests/agent/questions.csv
      ground_truth_csv: tests/agent/answers.csv
```

| Input | Default | What it does |
|---|---|---|
| `min_pass_rate` | `"0.85"` | Share of questions that must pass (0–1) |
| `extra_checks` | `""` (none) | Optional checks added **on top of** the default four, e.g. `"latency,cost:0.5"`. See below |
| `questions_csv` | `eval-data/questions.csv` | Where your questions file is, relative to your project root |
| `ground_truth_csv` | `eval-data/ground_truth.csv` | Where your answers file is |
| `stage` | `test` | Which stage of your pipeline the job runs in |
| `image` | the shared air-gapped eval image | The container the job runs in. Only change it if the kit owner gives you another image, e.g. one with extra tools your agent's MCP servers need |
| `runner_tags` | the shared eval runner | Which runner runs the job, as a list: `["my-team-runner"]` |
| `harness_ref` | `main` | Kit version downloaded during the job. **Keep it the same as `ref:`** |
| `harness_project` | `your-group/agent-eval` | Where the kit lives. Leave as is |

### Extra checks

Every question always gets the four default checks (correctness, completeness, relevance, grounding). With `extra_checks` you can add more. They run **in addition**, never instead, so each one is one more check a question must pass:

```yaml
    inputs:
      extra_checks: "latency,cost:0.5,used-tools"
```

| Name | Judge? | Fails when | Default limit |
|---|---|---|---|
| `latency` | no | The agent took longer than the limit (milliseconds) | 300000 (5 min) |
| `cost` | no | One answer cost more than the limit (USD) | 1.0 |
| `used-tools` | no | The agent called no tool at all (answered from memory) | — |
| `no-refusal` | no | The answer contains a refusal such as "I don't know" or "I don't have access" | — |
| `factuality` | yes | The answer contradicts the expected answer | — |
| `g-eval` | yes | Step-by-step correctness score is under the limit (0–1) | 0.7 |
| `context-recall` | yes | The tool outputs didn't contain the expected facts, i.e. the data never reached the agent (0–1) | 0.7 |
| `context-relevance` | yes | The tool outputs were mostly unrelated to the question (0–1) | 0.5 |

- `name:value` changes that check's limit, e.g. `latency:60000`. Checks marked — have no limit to change.
- Checks marked "Judge? yes" cost extra judge calls for every question.
- A misspelled or unknown name is skipped: that check does not run, and a warning with the valid names is printed in the job log. The other checks still run.
- The checks are defined in [extra_checks.json](extra_checks.json).

To change other job settings, such as the timeout, redefine just that part under the job name in your own `.gitlab-ci.yml`:

```yaml
agent-eval:
  timeout: 90m
```

---

## Versions

For now, use **`ref: main`**: you always get the latest version of the kit.

Later the kit may get version tags (`v1`, `v2`, ...). A tag is a frozen version that never changes, so later changes to the kit can't break your pipeline. When a tag exists and you want to use it, set it in **both** places:

```yaml
    ref: v1                 # version of the job definition
    inputs:
      harness_ref: v1       # version of the kit downloaded during the job
```

Then move to a newer version when you choose to.

---

## Things to know

- **The agent runs with all tools allowed.** The kit sets `permission_mode: bypassPermissions`, because nobody is there to approve tool use during a pipeline. It runs in a throwaway container, but your agent's tools can still reach whatever the runner can reach. Give your agent's credentials read-only access where you can.
- **The answer key is hidden from the agent.** During the job, `ground_truth.csv` is moved out of your project folder before the agent runs, so the agent can't find the expected answers by searching its own files. Your repository is not changed.
- **Each run costs model usage:** the agent's work plus about 5 judge calls per question.
- **Answers vary a little between runs.** That's normal for AI. It's why there's a pass rate instead of requiring 100%. If a question flips between pass and fail, make the question or the expected answer more specific.

---

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| `Access denied`, `403` or `not found` at `git clone` | This repo doesn't trust your project yet | Step 4 |
| `stage ... is not defined` / `chosen stage does not exist` | Your pipeline has no `test` stage | Add `test` to your `stages:`, or set the `stage` input |
| `cp: cannot stat ... questions.csv` / `mv: cannot stat ... ground_truth.csv` | The CSV files aren't where the job expects | Put them in `eval-data/`, or set `questions_csv` / `ground_truth_csv` |
| `No ground truth for question ids: [...]` | A question has no matching row in the answers file | Add the missing `id`s to `ground_truth.csv` |
| Job stays **pending** / `stuck because the project doesn't have any runners online` | Your project can't use the runner the kit picks | Step 5: ask your GitLab admin, or set `runner_tags` |
| `401`, `authentication_error`, `invalid api key` | The LiteLLM key in the kit's `promptfooconfig.yaml` is wrong or expired | Tell the kit owner |
| `model not found` / `Invalid model name` | A model name in the kit doesn't exist in LiteLLM | Tell the kit owner |
| `fetch failed`, `ECONNREFUSED`, `connection timed out` | The runner can't reach the LiteLLM address | Use a runner inside the company network (Step 5) |
| Every answer is "I couldn't access the data" | The runner can't reach your agent's data, or the agent has no tools configured | Step 5, and check your `.mcp.json` |
| Every grounding check fails with `NO EVIDENCE` | The agent answered without using any tool | Check the agent's tools work; ask questions that need data lookups |
| `Agent timed out after 600s` | One question took more than 10 minutes | Simplify the question, or ask the kit owner to raise `timeout_s` |
| Job stopped after 60 minutes | Too many questions or slow tools | Set `timeout:` under `agent-eval:` (see "Settings you can change") |

---

## Running it on your own computer

Useful for trying out new questions before you push. You need Node.js 22.22.2+, Python 3 and Claude Code installed, and npm set up for the internal npm mirror (for `npm ci`).

```powershell
git clone https://<your-gitlab>/your-group/agent-eval.git
```
```powershell
cd agent-eval
```
```powershell
npm ci
```

Point it at your project and its questions:

```powershell
$env:AGENT_DIR = "C:\path\to\your\project"
$env:EVAL_QUESTIONS_CSV = "C:\path\to\your\project\eval-data\questions.csv"
$env:EVAL_GROUND_TRUTH_CSV = "C:\path\to\your\project\eval-data\ground_truth.csv"
```

No key is needed here: the agent uses your own Claude Code setup, and the judge's LiteLLM settings come from the kit's `promptfooconfig.yaml`. Your computer must be able to reach the LiteLLM address (e.g. be on the company network or VPN).

Run the exam, get the pass/fail decision, and open the report in your browser:

```powershell
npm run eval
```
```powershell
npm run gate
```
```powershell
npm run view
```

Locally, your answer key stays inside your project folder, where the agent could find it. For a fair local result, keep `eval-data/` somewhere outside the project and point the two `EVAL_..._CSV` variables there.

---

## For the kit owner: LiteLLM settings

The judge's settings are in this repo's `promptfooconfig.yaml`. Replace the three `TODO` values once:

```yaml
defaultTest:
  options:
    provider:                                        # the JUDGE, via LiteLLM (OpenAI format)
      id: litellm:your-judge-model                   # the judge model's name in LiteLLM
      config:
        apiBaseUrl: https://your-litellm-address
        apiKey: your-litellm-key
```

- **The agent isn't configured here.** It runs `claude` on the runner, which uses the Claude Code configuration already set up there.
- **Pick a judge at least as strong as the agent's model**, and preferably a different one, because a model grading its own answers tends to be lenient.
- **To test a different judge model** without editing the file, use the fake agent with fixed answers, where you already know the right grades (q003 must fail):
  ```bash
  export LITELLM_API_BASE="https://your-litellm-address" LITELLM_API_KEY="your-litellm-key"
  ```
  ```bash
  AGENT_CLI="python evals/mocks/mock_claude.py" AGENT_DIR="." npx promptfoo eval --grader litellm:<other-model>
  ```
  `--grader` replaces the **whole** judge block for that run, including its address and key. That's why the two variables above are needed for this test.

⚠️ **About the key in the file.** Anyone who can read this repo can read the key, and so can every project that includes the template, because the job downloads this file. The key also stays in git history even after it's changed. Keep the repo **Private**, use a LiteLLM key **made only for evaluations** (with a budget limit in LiteLLM), and **rotate it** if the repo is ever shared more widely. To keep the key out of the file later, replace the value with `'{{ env.LITELLM_API_KEY }}'` and add `LITELLM_API_KEY` as a masked CI/CD variable.

### The air-gapped image

The shared job runs in an image that already contains everything it needs (promptfoo, Claude Code with its air-gapped configuration, Python 3, git), so it downloads nothing at run time. It's built from [docker/Dockerfile](docker/Dockerfile):

1. Fill in the `TODO` placeholders in the Dockerfile: the internal registry, the npm mirror, and your Claude Code configuration. Put the company CA certificate next to it as `docker/company-ca.crt`.
2. Build it and push it to the internal registry:
   ```bash
   docker build -t registry.company.internal/agent-eval:1 docker/
   ```
   ```bash
   docker push registry.company.internal/agent-eval:1
   ```
3. Set that name as the `image` input's default in `templates/agent-eval.gitlab-ci.yml`.

When you upgrade promptfoo or Claude Code, change the versions in the Dockerfile, build a **new tag** (`:2`), and update the `image` default. Projects pinned to an older kit version keep their older image until they upgrade.

If an agent's MCP servers need extra packages (things its `.mcp.json` starts with `npx`, `uvx`, `python`…), add them to the Dockerfile, or build a team-specific image `FROM` this one and give that team its name for the `image` input.
