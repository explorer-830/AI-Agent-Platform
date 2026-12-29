from backend.clients import llm_client
from backend.prompts import templates as prompts
from backend.services.interview_service.state import InterviewState


def switch_topic(state: InterviewState):
    prompt = prompts.TOPIC_TEMPLATE.format(
        candidate_analysis=state["candidate_analysis"],
        prev_data=state["prev_data"],
        curr_topic=state["curr_topic"],
    )
    return {"curr_topic": llm_client.request_text(prompt), "next_action": "switch_topic"}
