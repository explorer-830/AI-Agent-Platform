from backend.clients import llm_client
from backend.prompts import templates as prompts
from backend.services.interview_service.scoring import QuestionPackage
from backend.services.interview_service.state import InterviewState


def generate_question(state: InterviewState):
    package = llm_client.request_json(
        prompts.QUESTION_PROMPT,
        {
            "candidate_analysis": state["candidate_analysis"],
            "history": state["prev_data"],
            "next_action": state["next_action"],
            "curr_topic": state["curr_topic"],
        },
        QuestionPackage,
    )
    return {"curr_question": package.question, "curr_rubric": package.rubric.model_dump()}
