from backend.clients import llm_client
from backend.prompts import templates as prompts
from backend.utils.pdf_utils import analyze_pdf
from backend.services.interview_service.state import InterviewState


def analyze_candidate(state: InterviewState):
    candidate = analyze_pdf(state["pdf_path"])
    prompt = prompts.CANDIDATE_TEMPLATE.format(
        candidate=candidate, job_description=state["job_description"]
    )
    return {"candidate_analysis": llm_client.request_text(prompt)}
