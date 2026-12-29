from backend.services.interview_service.state import InterviewState


def save_interview(state: InterviewState):
    record = {
        "round": state["interview_round"],
        "question": state["curr_question"],
        "answer": state["curr_answer"],
        "rubric": state.get("curr_rubric", {}),
        "evaluation": state["curr_evaluation"],
    }
    return {"prev_data": [*state["prev_data"], record]}
