"""Offline stand-in for the LLM judge, ONLY for dry-running the harness (no model endpoint needed).

Registered as the Inspect model "mockjudge/mock".
Rubric checks pass when every number in the ground truth appears in the answer.
Grounding marks every claim as supported (the "no tool output" case is handled before the judge is called).
Never use this for real scoring.
"""
import json
import re

from inspect_ai.model import ModelAPI, ModelOutput, modelapi


def _nums(s):
    return set(re.findall(r"\d+(?:\.\d+)?", s or ""))


def _tag(text, name):
    m = re.search(rf"<{name}>\n(.*?)\n</{name}>", text, re.S)
    return m.group(1).strip() if m else ""


class MockJudgeAPI(ModelAPI):
    def __init__(self, model_name, base_url=None, api_key=None, config=None, **kwargs):
        super().__init__(model_name=model_name, base_url=base_url, api_key=api_key)

    async def generate(self, input, tools, tool_choice, config):
        prompt = "\n".join(m.text for m in input)
        answer = _tag(prompt, "agent_answer")
        if prompt.startswith("GROUNDING:"):
            reply = {"claims": [{"claim": answer, "supported": True, "why": "mock"}]}
        else:
            missing = _nums(_tag(prompt, "ground_truth_answer")) - _nums(answer)
            if missing:
                reply = {"score": 0.0, "reason": f"mock: answer is missing/contradicts {sorted(missing)}"}
            else:
                reply = {"score": 1.0, "reason": "mock: all ground-truth numbers present"}
        return ModelOutput.from_content(self.model_name, json.dumps(reply))


@modelapi(name="mockjudge")
def mockjudge():
    return MockJudgeAPI
