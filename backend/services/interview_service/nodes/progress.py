from backend.services.interview_service.state import InterviewState


def set_continue(state: InterviewState):
    return {"next_action": "continue"}


def update_interview_round(state: InterviewState):
    return {"interview_round": state["interview_round"] + 1}
