"""Offline stand-in for the LLM judge, ONLY for dry-running the harness (no model endpoint needed).

GEval checks pass when every number in the Expected Output appears in the Actual Output.
Faithfulness checks pass whenever the agent returned some tool output.
Never use this for real scoring.
"""
import re

from deepeval.models import DeepEvalBaseLLM


def _nums(s):
    return set(re.findall(r"\d+(?:\.\d+)?", s or ""))


def _section(prompt, label):
    m = re.search(rf"{label}:\n(.*?)(?:\n\n[A-Z][\w ]+:\n|\Z)", prompt, re.S)
    return m.group(1).strip() if m else ""


class MockJudge(DeepEvalBaseLLM):
    def __init__(self):
        super().__init__("mock-judge")

    def load_model(self):
        return self

    def get_model_name(self):
        return "mock-judge"

    def generate(self, prompt: str, schema=None):
        name = getattr(schema, "__name__", "")
        if name == "ReasonScore":  # GEval
            actual, expected = _section(prompt, "Actual Output"), _section(prompt, "Expected Output")
            missing = _nums(expected) - _nums(actual) if expected else set()
            if missing:
                return schema(score=0, reason=f"mock: answer is missing/contradicts {sorted(missing)}")
            return schema(score=10, reason="mock: all ground-truth numbers present")
        if name == "Steps":
            return schema(steps=["mock step"])
        if name == "Truths":  # Faithfulness: facts from the retrieval context
            return schema(truths=[prompt])
        if name == "Claims":  # Faithfulness: the whole answer as one claim
            return schema(claims=[prompt.rsplit("AI Output:", 1)[-1].rsplit("JSON:", 1)[0].strip()])
        if name == "Verdicts":  # supported unless the agent returned no tool output at all
            ctx = prompt.rsplit("Retrieval Contexts:", 1)[-1]
            return schema(verdicts=[{"verdict": "no" if "NO EVIDENCE" in ctx else "yes"}])
        if name == "FaithfulnessScoreReason":
            return schema(reason="mock: grounding computed from numeric overlap")
        raise NotImplementedError(f"mock judge has no answer for schema {name!r}")

    async def a_generate(self, prompt: str, schema=None):
        return self.generate(prompt, schema)
