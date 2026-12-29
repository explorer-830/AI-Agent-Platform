import json

from backend.clients import llm_client
from backend.prompts import templates as prompts
from backend.services.interview_service.scoring import ReportSummary, average_score
from backend.services.interview_service.state import InterviewState


def generate_report(state: InterviewState):
    history = state["prev_data"]
    score = average_score(history)
    # The report needs answer facts and judgments, not repeated schemas/weight maps.
    report_history = [
        {"round": item.get("round"), "question": item.get("question", ""),
         "answer": item.get("answer", ""),
         "evaluation": {key: item["evaluation"].get(key) for key in
                        ("score", "reason", "weakness", "requirements", "explicit_errors")}}
        for item in history
    ]
    summary = llm_client.request_json(
        prompts.REPORT_PROMPT,
        {"history": report_history, "backend_average_score": score},
        ReportSummary,
    )
    report = {"综合评分": score, **summary.model_dump()}
    return {"final_report": json.dumps(report, ensure_ascii=False)}
