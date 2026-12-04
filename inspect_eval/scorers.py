"""Evaluation rules: the four checks every test must pass.

| scorer       | what the judge checks                                                  | threshold |
|--------------|------------------------------------------------------------------------|-----------|
| correctness  | facts agree with the ground truth; any contradiction scores 0          | 0.7       |
| completeness | share of ground-truth facts the answer includes                        | 0.7       |
| relevance    | answers the question directly                                          | 0.7       |
| grounding    | share of the answer's claims supported by the agent's tool outputs     | 0.8       |

Inspect has no built-in rubric-with-threshold or faithfulness scorer of this shape, so both are
written here. The judge is the model given the "grader" role (see task.py).
Each Score's value is 0-1; metadata["passed"] says whether it met its threshold.
"""
from __future__ import annotations

import json
import re

from inspect_ai.model import GenerateConfig, get_model
from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import TaskState

from eval_config import JUDGE_MODEL

THRESHOLDS = {"correctness": 0.7, "completeness": 0.7, "relevance": 0.7, "grounding": 0.8}

RUBRICS = {
    "correctness": """CORRECTNESS: Does the agent's answer state the same facts as the ground-truth answer?
Every number, name, date and entity that appears in both must agree. Rounding and wording
differences are fine. Any contradiction of the ground truth means score 0.
Score 1.0 if fully consistent, 0.5 if partly correct, 0.0 if wrong or contradictory.""",
    "completeness": """COMPLETENESS: Does the agent's answer include every fact that the ground-truth answer contains?
Extra correct detail is fine. Score = fraction of ground-truth facts present (0.0-1.0).
Name any missing fact in your reason.""",
    "relevance": """RELEVANCE: Does the agent's answer directly address the question, without drifting into
unrelated content, refusing, or asking the user to do the work?
Score 1.0 if fully on-topic and direct, lower for padding or digressions, 0.0 if it does not answer.""",
}

RUBRIC_PROMPT = """You are grading an AI agent's answer to a question about company data.

<question>
{question}
</question>
{ground_truth_block}
<agent_answer>
{answer}
</agent_answer>

{rubric}

Reply with only a JSON object: {{"score": <number from 0.0 to 1.0>, "reason": "<one or two sentences>"}}"""

GROUNDING_PROMPT = """GROUNDING: You check whether an AI agent's answer is supported by the data its tools returned.

<evidence>
{evidence}
</evidence>

<agent_answer>
{answer}
</agent_answer>

List every factual claim in the agent's answer. For each, decide whether the evidence supports it.
A claim is supported only if the evidence states it or it follows directly from the evidence
(simple arithmetic and rounding are fine). General knowledge is not evidence.

Reply with only a JSON object:
{{"claims": [{{"claim": "<claim>", "supported": true or false, "why": "<short reason>"}}]}}"""


def judge():
    """The LLM judge: the model given the "grader" role, else JUDGE_MODEL."""
    return get_model(role="grader", default=JUDGE_MODEL)


def _parse_json(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _result(name: str, value: float, explanation: str, **meta) -> Score:
    value = max(0.0, min(1.0, float(value)))
    threshold = THRESHOLDS[name]
    return Score(
        value=value,
        explanation=explanation,
        metadata={"threshold": threshold, "passed": value >= threshold, **meta},
    )


def _agent_failed(name: str, state: TaskState) -> Score | None:
    error = state.metadata.get("agent_error")
    return _result(name, 0.0, f"Not judged, the agent failed: {error}") if error else None


def _rubric_scorer(name: str, use_ground_truth: bool):
    async def score(state: TaskState, target: Target) -> Score:
        if failed := _agent_failed(name, state):
            return failed
        gt_block = f"\n<ground_truth_answer>\n{target.text}\n</ground_truth_answer>\n" if use_ground_truth else ""
        prompt = RUBRIC_PROMPT.format(
            question=state.input_text,
            ground_truth_block=gt_block,
            answer=state.output.completion,
            rubric=RUBRICS[name],
        )
        reply = await judge().generate(prompt, config=GenerateConfig(max_tokens=1000))
        data = _parse_json(reply.completion)
        if not data or "score" not in data:
            return _result(name, 0.0, f"Judge reply could not be read: {reply.completion[:500]}")
        return _result(name, data["score"], str(data.get("reason", "")))

    return score


@scorer(metrics=[mean()])
def correctness():
    return _rubric_scorer("correctness", use_ground_truth=True)


@scorer(metrics=[mean()])
def completeness():
    return _rubric_scorer("completeness", use_ground_truth=True)


@scorer(metrics=[mean()])
def relevance():
    return _rubric_scorer("relevance", use_ground_truth=False)


@scorer(metrics=[mean()])
def grounding():
    """Share of the answer's claims supported by what the agent's tools actually returned."""

    async def score(state: TaskState, target: Target) -> Score:
        if failed := _agent_failed("grounding", state):
            return failed
        evidence = state.metadata.get("evidence") or []
        if not evidence:
            return _result("grounding", 0.0, "NO EVIDENCE: the agent returned no tool output for this answer.")

        prompt = GROUNDING_PROMPT.format(evidence="\n\n".join(evidence), answer=state.output.completion)
        reply = await judge().generate(prompt, config=GenerateConfig(max_tokens=3000))
        data = _parse_json(reply.completion)
        claims = (data or {}).get("claims")
        if not isinstance(claims, list):
            return _result("grounding", 0.0, f"Judge reply could not be read: {reply.completion[:500]}")
        if not claims:
            return _result("grounding", 1.0, "The answer makes no factual claims.", claims=[])

        unsupported = [c for c in claims if not c.get("supported")]
        value = (len(claims) - len(unsupported)) / len(claims)
        if unsupported:
            explanation = f"{len(unsupported)} of {len(claims)} claims not supported by the tool outputs: " + "; ".join(
                f"{c.get('claim')} ({c.get('why', '')})" for c in unsupported
            )
        else:
            explanation = f"All {len(claims)} claims are supported by the tool outputs."
        return _result("grounding", value, explanation, claims=claims)

    return score
