"""Stand-in for `claude -p ... --output-format stream-json` so the harness can be dry-run
without the real agent or a model endpoint. Emits the same event shapes Claude Code does.
q003 is answered wrongly on purpose so the dry run shows a failure.
"""
import json
import sys

question = sys.argv[sys.argv.index("-p") + 1]
canned = {
    "revenue": ("SELECT sum(amount) FROM revenue WHERE quarter='2026Q3' -> 4213877.12", "Q3 2026 revenue was about $4.2M."),
    "region": ("region,new_customers\nEMEA,312\nNA,298\nAPAC,201", "EMEA had the most new customers in October 2026, with 312."),
    "tickets": ("open billing tickets: 17", "There are 12 open billing tickets."),
    "products": ("Widget Pro 9120\nWidget Mini 8011\nGadget X 7450", "The top 3 products in 2026 were Widget Pro, Widget Mini and Gadget X."),
}
key = next((k for k in canned if k in question.lower()), "revenue")
tool_out, answer = canned[key]


def emit(e):
    print(json.dumps(e), flush=True)


emit({"type": "system", "subtype": "init", "tools": ["mcp__warehouse__query"]})
emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "mcp__warehouse__query", "input": {"q": question}}]}})
emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": tool_out}]}]}})
emit({"type": "assistant", "message": {"content": [{"type": "text", "text": answer}]}})
emit({"type": "result", "subtype": "success", "is_error": False, "result": answer, "num_turns": 2, "duration_ms": 5, "total_cost_usd": 0.0})
