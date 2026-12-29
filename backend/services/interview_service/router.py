from backend.services.interview_service.state import InterviewState


def route_interview(state: InterviewState) -> str:
    if state["interview_round"] > 5:
        return "end"
    if state["curr_evaluation"]["score"] < 80:
        return "continue"
    return "switch_topic"
