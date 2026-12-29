from typing import NotRequired, TypedDict


class InterviewState(TypedDict):
    pdf_path: str
    job_description: str
    curr_question: str
    curr_answer: str
    curr_rubric: NotRequired[dict]
    interview_round: int
    prev_data: list[dict]
    curr_evaluation: dict
    candidate_analysis: str
    next_action: str
    curr_topic: str
    final_report: str
