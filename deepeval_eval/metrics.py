"""Evaluation rules: the four checks every test must pass.

| metric       | DeepEval metric      | threshold |
|--------------|----------------------|-----------|
| Correctness  | GEval (custom steps) | 0.7       |
| Completeness | GEval (custom steps) | 0.7       |
| Relevance    | GEval (custom steps) | 0.7       |
| Grounding    | FaithfulnessMetric   | 0.8       |

GEval scores are normalised to 0-1. Faithfulness = share of the answer's claims that are
supported by the retrieval_context, which here is the text of the agent's tool results.
"""
from deepeval.metrics import FaithfulnessMetric, GEval
from deepeval.test_case import SingleTurnParams as P

import eval_config


def judge_model():
    if eval_config.JUDGE == "mock":
        from mocks.mock_judge import MockJudge

        return MockJudge()
    from deepeval.models import AnthropicModel

    return AnthropicModel(model=eval_config.JUDGE_MODEL, temperature=0)


def build_metrics():
    judge = judge_model()
    common = dict(model=judge, async_mode=True)

    correctness = GEval(
        name="Correctness",
        evaluation_params=[P.INPUT, P.ACTUAL_OUTPUT, P.EXPECTED_OUTPUT],
        evaluation_steps=[
            "The Input is a question about company data; the Expected Output is the ground-truth answer.",
            "Check whether the Actual Output states the same facts as the Expected Output.",
            "Every number, name, date and entity that appears in both must agree. Rounding and wording differences are fine.",
            "Any contradiction of the Expected Output means the lowest score.",
            "Give the highest score if fully consistent, a middle score if partly correct, the lowest if wrong or contradictory.",
        ],
        threshold=0.7,
        **common,
    )

    completeness = GEval(
        name="Completeness",
        evaluation_params=[P.INPUT, P.ACTUAL_OUTPUT, P.EXPECTED_OUTPUT],
        evaluation_steps=[
            "List every distinct fact contained in the Expected Output (the ground-truth answer).",
            "Check which of those facts appear in the Actual Output. Extra correct detail is fine.",
            "The score is the fraction of ground-truth facts present in the Actual Output.",
            "Name any missing fact in your reason.",
        ],
        threshold=0.7,
        **common,
    )

    relevance = GEval(
        name="Relevance",
        evaluation_params=[P.INPUT, P.ACTUAL_OUTPUT],
        evaluation_steps=[
            "Check whether the Actual Output directly addresses the question in the Input.",
            "Penalise drifting into unrelated content, padding, refusing, or asking the user to do the work.",
            "Give the highest score if fully on-topic and direct, the lowest if it does not answer the question.",
        ],
        threshold=0.7,
        **common,
    )

    # Grounding: are the answer's claims supported by what the agent's tools actually returned?
    grounding = FaithfulnessMetric(threshold=0.8, include_reason=True, **common)

    return [correctness, completeness, relevance, grounding]
