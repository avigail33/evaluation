# Choosing an agent evaluation framework: promptfoo vs Inspect AI vs DeepEval

## Summary

We built the **same end-to-end evaluation of our Claude Code agent** three times, once on each of the leading open-source evaluation frameworks: **promptfoo**, **Inspect AI** and **DeepEval**. All three used the same questions, the same answer key, the same way of running the agent and the same pass/fail rules. That makes this a like-for-like comparison of the frameworks themselves.

**Recommendation: promptfoo.** It gives the best results UI by a clear margin, it's configured in a single readable YAML file with fully customizable metrics, and its reports can be shared with anyone without installing anything. The other two can grade the agent just as well, but they're harder to read, harder to configure, or (in DeepEval's case) have no local UI at all.

| | promptfoo | Inspect AI | DeepEval |
|---|---|---|---|
| **Results UI** | ✅ Clear, comfortable, interactive | ⚠️ Exists, but hard to read | ❌ None (cloud service only) |
| **Shareable report** | ✅ One HTML file, opens anywhere | ❌ | ❌ |
| **Configuration** | ✅ One YAML file | Python code | Python code |
| **Custom metrics** | ✅ Written in YAML | Written in Python | Written in Python |
| **CI integration (GitLab)** | ✅ Built and reusable across projects | ❌ Not built | ❌ Not built |

---

## 1. How the comparison was set up

To compare the frameworks rather than the setups, all three implementations share:

- **The same test data:** one questions file and one answer-key file, joined by question ID.
- **The same agent run:** each framework runs the real agent (`claude -p`) inside the agent's own project, so the agent uses its own instructions, tools and data connections. The text of every tool result is collected as evidence.
- **The same four checks**, each scored from 0 to 1 by an AI judge (Claude Opus):

  | Check | What the judge decides | Pass mark |
  |---|---|---|
  | Correctness | Do the facts agree with the answer key? Any contradiction scores lowest | 0.7 |
  | Completeness | Does the answer include every fact in the answer key? | 0.7 |
  | Relevance | Does it answer the question directly? | 0.7 |
  | Grounding | Is every claim backed by what the agent's tools actually returned (not invented)? | 0.8 |

- **The same pass/fail rule:** the run fails if any critical question fails or if fewer than 85% of questions pass.
- **The same test run:** a controlled run in which one of four answers is deliberately wrong (question q003 says 12 tickets where the answer key says 17), so we can see how each framework presents a failure.

All three produced the **same grades** (3 of 4 passed, q003 failed on correctness and completeness). **The differences are entirely in how results are presented, how the evaluation is configured, and how it fits into our workflow.**

---

## 2. How each framework works

### promptfoo

A test-and-evaluation tool for AI applications. Everything is declared in **one YAML file**: the prompt, the agent connection, the judge model, and the list of metrics with their criteria and pass marks. promptfoo runs each question through the agent, applies each metric, and writes the results as both a data file and a ready-to-open HTML report. A small Python adapter connects promptfoo to the agent.

### Inspect AI

An evaluation framework from the UK AI Security Institute, aimed at AI research and safety testing. An evaluation is a **Python "task"**: a dataset, a "solver" (here, the code that runs the agent) and a list of "scorers" (the metrics). Each run produces a single packed log file (`.eval`). Inspect provides no ready-made metric with a threshold or for grounding, so all four checks had to be **written as Python code**, judge prompts included.

### DeepEval

A Python testing library for AI applications. Metrics are **Python objects**. Our three rubric checks use DeepEval's `GEval`, where the judge follows a list of evaluation steps, and grounding uses its built-in `FaithfulnessMetric`. DeepEval scores the answers and returns results to Python. Its results interface is **Confident AI**, a separate cloud service. Without it there's nothing to look at except the program's own output.

---

## 3. User interface: how you see the results

This is where the frameworks differ the most, and where the decision is made. An evaluation is only useful if people can quickly see **what failed and why**.

### promptfoo: clear, comfortable and shareable

![promptfoo HTML report](docs/images/promptfoo-report.png)

*promptfoo's HTML report from the controlled run.*

How you see the results:

- **HTML report:** each run produces `report.html`, **one self-contained file** that opens in any browser by double-clicking. No installation, no server, no internet. It can be emailed, attached to a ticket, or downloaded from a CI job.
- **Interactive viewer:** `promptfoo view` opens the same results in a richer local web app, with filters, charts, column selection, and drill-down into every check.
- **Terminal:** the run itself prints a per-question table with PASS/FAIL and each answer.

Why it works so well:

- **Summary at the top:** total results, pass rate, passed, failed and errors, as large, color-coded figures.
- **Everything about a question in one row:** the question, the expected answer and the **agent's actual answer**, side by side.
- **Clear verdict per question:** a green **PASS** or red **FAIL** badge, the overall score, and a labelled pill for each metric (`correctness 1.00`, `grounding 1.00`, …).
- **The judge's reason** right under the answer, so a failure explains itself.
- **Built-in search and a status filter** (all / passing / failing / errors), and **"View detail"** for everything else.

A product owner, a QA engineer or a manager can open the file and understand the result in seconds.

### Inspect AI: a UI exists, but it's hard to read

![Inspect AI viewer](docs/images/inspect-viewer.webp)

*Inspect AI's viewer from the same controlled run.*

How you see the results:

- **Local viewer:** `inspect view` starts a local web server that reads the `.eval` log files. A VS Code extension can also open them.
- **No shareable report:** the `.eval` file is a packed data file, not a web page. Anyone who wants to look at results needs Inspect (Python) or VS Code with the extension installed. Inspect can export a static site, but that's a folder of files that needs a web server, not something to double-click.
- **Terminal:** only the **average** of each metric. There's no per-question breakdown.

Why it's hard to read (all visible in the screenshot above):

- **The failure doesn't stand out.** Question q003 **failed**, yet it shows the **same green ✓** as the passing questions. The icon means "finished running", not "passed". The only sign of failure is a `0` among the score columns.
- **No PASS/FAIL verdict** per question, and **no overall pass rate**. You have to compare each score against its threshold yourself.
- **The agent's answer isn't visible in the list.** The ANSWER column is empty, so you must open each question to see what the agent actually said.
- **Bare numbers** (`1`, `0`) without labels, thresholds or the judge's reasons. The explanation is a click away for each question.
- **A developer-oriented layout:** run IDs, token counts, durations, and tabs such as *Task*, *Models*, *Activity* and *JSON* compete for attention with the actual results.

Inspect's per-question detail view is thorough: it shows the full agent transcript and a claim-by-claim grounding breakdown, which is useful for a developer debugging one failure. But as a way for a team to **see the state of the agent at a glance**, it's much weaker than promptfoo.

### DeepEval: no local UI at all

How you see the results:

- **No viewer and no report.** In our setup, the results are the program's text output and a JSON data file, which you read in a text editor.
- **Its only UI is a cloud service (Confident AI).** That needs an account and **uploads the questions, the agent's answers and the tool data to a third party**. That isn't acceptable for internal company data, so it's switched off here.
- **Terminal:** "Running agent…", "Judging…", then a single line such as `3/4 passed`.

Turning DeepEval's results into something people can look at would mean **building and maintaining our own reporting**.

### UI comparison

| | promptfoo | Inspect AI | DeepEval |
|---|---|---|---|
| Visual results UI | ✅ HTML report + interactive viewer | ⚠️ Local viewer | ❌ None locally (cloud only) |
| Overall pass rate shown | ✅ | ❌ (averages per metric only) | ❌ (text line only) |
| PASS/FAIL per question | ✅ Color-coded badge | ❌ Same green ✓ for pass and fail | ❌ |
| Agent's answer next to the expected answer | ✅ | ❌ Answer column empty in the list | ❌ (in the JSON) |
| Judge's reason visible | ✅ Under each answer | One click per question | In the JSON |
| Search and filter by status | ✅ | Text filter only | ❌ |
| Share with someone who has nothing installed | ✅ Send one HTML file | ❌ | ❌ |
| Data stays internal | ✅ | ✅ | ⚠️ Only without its UI |
| Suitable for non-developers | ✅ | ❌ | ❌ |

---

## 4. Configuration and metrics

### promptfoo: one YAML file, customizable metrics

Everything about the evaluation lives in **one declarative YAML file**:

```yaml
defaultTest:
  options:
    provider: anthropic:messages:claude-opus-5-5   # the judge model
  assert:
    - type: llm-rubric            # a custom metric
      metric: correctness         # its name in the report
      threshold: 0.7              # its pass mark
      value: |                    # its criteria, in plain language
        Does the answer state the same facts as the ground truth?
        Any contradiction of the ground truth means score 0.
    - type: context-faithfulness  # a built-in metric (grounding)
      metric: grounding
      threshold: 0.8
```

- **Custom metrics without code:** a new check is a few lines of YAML with a name, a pass mark and criteria written in plain language (`llm-rubric`). Changing what "correct" means is a text edit.
- **Built-in metrics** are ready to use in the same file: grounding (`context-faithfulness`), factuality, similarity, string and regex checks, JSON validation, cost and latency limits, and many more. They can be mixed freely with custom ones.
- **Readable by anyone:** a reviewer, QA engineer or product owner can read the file and see exactly how the agent is graded, and change it, without being a Python developer.
- **One place for the judge's settings:** the judge reaches our internal LiteLLM through a short block in the same file. Switching the judge model is a one-word change.

### Inspect AI and DeepEval: configuration is code

- **Inspect AI:** the evaluation is defined in Python across several files (settings, task, scorers). It has no ready-made metric with a pass mark and no grounding metric, so **all four metrics had to be written as Python code**, with their judge prompts and the parsing of the judge's replies. Changing a criterion means editing and testing code, and the metrics are ours to maintain.
- **DeepEval:** metrics are Python objects (`GEval` with evaluation steps, `FaithfulnessMetric`) configured in code. It's more flexible than Inspect, but still a programming task, and in our setup changing the judge to a different provider (such as LiteLLM) also means changing code.

| | promptfoo | Inspect AI | DeepEval |
|---|---|---|---|
| Where the evaluation is defined | **One YAML file** | Several Python files | Several Python files |
| Add or change a metric | **Edit YAML** (plain-language criteria) | Write Python | Write Python |
| Built-in grounding metric | ✅ | ❌ (we wrote it) | ✅ |
| Built-in metric library | ✅ Large | ⚠️ Small, research-oriented | ✅ Large |
| Change pass marks | Edit a number in YAML | Edit code | Edit code |
| Change the judge model / route via LiteLLM | One line in YAML | One setting | Code change |
| Can a non-developer review the grading rules? | ✅ | ❌ | ❌ |

---

## 5. Team workflow and CI

- **promptfoo** is the only one with a **ready GitLab setup**: a pipeline for this repo, plus a **shared template** that any project can include in a few lines to evaluate its own agent against its own questions. CI users get the gate report in the job log and a **downloadable `report.html`** that opens straight in the browser.
- **Inspect AI** and **DeepEval** would need their GitLab pipelines built from scratch. Even then, CI users would download a `.eval` log that needs Inspect installed to view, or a JSON file with no viewer at all.

| | promptfoo | Inspect AI | DeepEval |
|---|---|---|---|
| GitLab pipeline | ✅ Built | ❌ | ❌ |
| Reusable template for other projects | ✅ Built | ❌ | ❌ |
| What a CI user downloads | `report.html`, opens in the browser | `.eval`, needs Inspect to view | `.json`, no viewer |

---

## 6. Where the alternatives are stronger

For a balanced view:

- **Inspect AI** has the most detailed per-question debugging view: the complete agent transcript and a claim-by-claim grounding breakdown. It also has built-in repeat runs to measure consistency, and sends no usage data. It's a strong tool for a developer investigating **one** failure in depth. It's not a good way for a team to follow results.
- **DeepEval** fits naturally into an existing Python test suite (it works with pytest), and its `GEval` step-by-step scoring tends to be very consistent. Its value depends on its cloud UI, which we can't use with internal data.

### promptfoo's trade-offs, and how they're handled

- **Needs Node.js** as well as Python. It's installed once, and the CI image already includes both.
- **Sends anonymous usage statistics by default.** This is switched off in our CI with one setting (`PROMPTFOO_DISABLE_TELEMETRY=1`).
- **The HTML report's layout is fixed** (columns follow the test variables). It's already clear as is, and the interactive viewer lets users hide or show columns.

None of these affect the quality of the evaluation or the experience of the people reading the results.

---

## 7. Conclusion

All three frameworks can grade our agent correctly: in a like-for-like test they produced identical results. The decision comes down to **who can use the results, and how easily the evaluation can be maintained**:

1. **UI:** promptfoo shows the state of the agent clearly at a glance, with pass rate, PASS/FAIL per question, the agent's answer next to the expected one, and the judge's reasons, in a report anyone can open. Inspect AI's viewer is hard to read and hides failures behind identical green icons. DeepEval has no local UI at all.
2. **Configuration:** promptfoo is defined in one readable YAML file, with custom metrics written in plain language alongside a large library of built-in ones. The alternatives require Python code for every change.
3. **Adoption:** promptfoo is already integrated into GitLab, with a reusable template for every project.

**promptfoo is the recommended framework for evaluating our agents.** Inspect AI can stay available as an optional tool for in-depth debugging, since it reads the same test data.
