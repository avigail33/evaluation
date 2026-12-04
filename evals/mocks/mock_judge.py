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

    # --- Optional extra checks (extra_checks.json) ---
    if "<expert_answer>" in text:  # factuality: D (disagreement) when a ground-truth number is missing
        expert = re.search(r"<expert_answer>(.*?)</expert_answer>", text, re.S).group(1)
        submitted = re.search(r"<submitted_answer>(.*?)</submitted_answer>", text, re.S).group(1)
        missing = _nums(expert) - _nums(submitted)
        verdict = {"category": "D" if missing else "C", "reason": f"mock: missing {sorted(missing)}" if missing else "mock: same facts"}
        return {"output": json.dumps(verdict)}

    if '{"steps":' in text:  # g-eval step 1: propose evaluation steps
        return {"output": json.dumps({"steps": ["Compare the facts in the answer with the criteria."]})}

    if "**Evaluation Steps**" in text:  # g-eval step 2: score 0-10 = are the criteria's numbers in the reply?
        criteria = re.search(r"\*\*Evaluation Criteria\*\*(.*?)\*\*Evaluation Steps\*\*", text, re.S).group(1)
        reply = re.search(r"\*\*Reply\*\*(.*?)\*\*OUTPUT FORMAT\*\*", text, re.S).group(1)
        missing = _nums(criteria) - _nums(reply)
        return {"output": json.dumps({"score": 0 if missing else 10, "reason": f"mock: missing {sorted(missing)}" if missing else "mock: same facts"})}

    if "[Attributed]" in text and text.rstrip().endswith("classification:"):  # context-recall
        tail = text[text.rindex("context:"):]
        attributed = "NO EVIDENCE" not in tail
        answer = re.findall(r"answer:(.*)", tail)[-1].strip()
        return {"output": f"1. {answer} So [{'Attributed' if attributed else 'Not Attributed'}]"}

    if text.rstrip().endswith("candidate sentences:"):  # context-relevance: quote the context back
        context_text = text[text.rindex("context:") + len("context:"): text.rindex("candidate sentences:")].strip()
        return {"output": "Insufficient Information" if "NO EVIDENCE" in context_text else context_text}

    if text.rstrip().endswith("statements:"):  # context-faithfulness step 1: split answer into statements
        return {"output": re.findall(r"answer:(.*)", text)[-1].strip()}

    # context-faithfulness step 2: verdict per statement
    return {"output": "Final verdict for each statement in order: Yes."}
