"""Offline stand-in for the LLM judge, ONLY for dry-running the harness (no model endpoint needed).
Rubric checks pass when every number in the ground truth appears in the answer.
Never use this for real scoring.
"""
import json
import re


def _nums(s):
    return set(re.findall(r"\d+(?:\.\d+)?", s or ""))


def call_api(prompt, options, context):
    text = prompt
    try:  # llm-rubric sends a JSON chat array
        text = "\n".join(m.get("content", "") for m in json.loads(prompt))
    except (ValueError, TypeError, AttributeError):
        pass

    if "<Rubric>" in text:  # llm-rubric
        output = re.findall(r"<Output>(.*?)</Output>", text, re.S)[-1]  # last one; earlier ones are examples
        gt = re.search(r"Ground-truth answer:(.*)", text)
        missing = _nums(gt.group(1)) - _nums(output) if gt else set()
        ok = not missing
        reason = "mock: all ground-truth numbers present" if ok else f"mock: answer is missing/contradicts {sorted(missing)}"
        return {"output": json.dumps({"pass": ok, "score": 1.0 if ok else 0.0, "reason": reason})}

    if text.rstrip().endswith("statements:"):  # context-faithfulness step 1: split answer into statements
        return {"output": re.findall(r"answer:(.*)", text)[-1].strip()}

    # context-faithfulness step 2: verdict per statement
    return {"output": "Final verdict for each statement in order: Yes."}
