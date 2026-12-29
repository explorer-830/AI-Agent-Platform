import logging

from backend.clients import llm_client
from backend.prompts import templates as prompts
from backend.services.interview_service.scoring import (
    SCORING_VERSION, WEIGHTS, LEVEL_VALUES, Rubric, Evaluation,
    validate_evaluation, calculate_score,
)
from backend.services.interview_service.state import InterviewState


logger = logging.getLogger(__name__)


def get_question_rubric(state: InterviewState):
    """Old checkpoints have no rubric: generate one for the unchanged question."""
    stored = state.get("curr_rubric")
    if stored:
        return Rubric.model_validate(stored)
    return llm_client.request_json(
        prompts.RUBRIC_PROMPT,
        {"question": state["curr_question"]},
        Rubric,
    )


def evaluate_answer(state: InterviewState):
    answer = state["curr_answer"]
    rubric = get_question_rubric(state)
    if not answer.strip():
        # A fact the backend can establish; do not ask the model to guess emptiness.
        data = {
            name: {"level": "none", "reason": "回答为空", "evidence": []}
            for name in WEIGHTS
        }
        data.update({
            "requirements": [
                {"requirement_id": item.id, "status": "not_explained",
                 "reason": "未提供回答", "evidence": []} for item in rubric.requirements
            ],
            "explicit_errors": [], "answer_kind": "empty",
            "reason": "未提供回答，无法评估本题能力。", "weakness": "缺少回答内容。",
            "follow_up": "请先给出你对这道题的思路。",
        })
    else:
        evaluation = llm_client.request_json(
            prompts.EVALUATION_PROMPT,
            {"question": state["curr_question"], "rubric": rubric.model_dump(), "answer": answer},
            Evaluation,
            validator=lambda value: validate_evaluation(value.model_dump(), rubric, answer),
        )
        data = evaluation.model_dump()
    evaluation = validate_evaluation(data, rubric, answer)
    result = evaluation.model_dump()
    result.update({"score": calculate_score(evaluation), "scoring_version": SCORING_VERSION,
                   "weights": WEIGHTS.copy(), "level_values": LEVEL_VALUES.copy()})
    logger.debug("本题评分: %s", result["score"])
    return {"curr_evaluation": result, "curr_answer": answer, "curr_rubric": rubric.model_dump()}
