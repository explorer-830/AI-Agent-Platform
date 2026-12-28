import os
import logging
from typing import TypedDict, NotRequired
from langgraph.graph import StateGraph,START,END
from openai import OpenAI
from dotenv import load_dotenv
import json
from pypdf import PdfReader
from pypdf.errors import PdfReadError
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from app.prompts import templates as prompts
from app.scoring import (
    SCORING_VERSION, WEIGHTS, LEVEL_VALUES, Rubric, QuestionPackage,
    Evaluation, ReportSummary, validate_evaluation, calculate_score, average_score,
)
logger = logging.getLogger(__name__)

load_dotenv()
client=OpenAI(base_url="https://api.deepseek.com",
              api_key=os.getenv("Deepseek_API_KEY"))

class InterviewState(TypedDict):
    pdf_path:str
    job_description:str
    curr_question:str
    curr_answer:str
    curr_rubric:NotRequired[dict]
    interview_round:int
    prev_data:list[dict]
    curr_evaluation:dict
    candidate_analysis:str
    next_action:str
    curr_topic:str
    final_report:str


def analyze_candidate(state:InterviewState):
    candidate=analyze_pdf(state['pdf_path'])
    job_description=state['job_description']
    prompt = prompts.CANDIDATE_TEMPLATE.format(
        candidate=candidate, job_description=job_description
    )
    response = client.chat.completions.create(
        model="deepseek-v4-flash",
        messages=[{"role": "system", "content": prompt}],
    )
    analysis=response.choices[0].message.content
    return {"candidate_analysis":analysis}

def request_json(system_prompt, payload, contract, validator=None):
    """Validate JSON/semantics; allow one correction, never accept invalid output."""
    schema = json.dumps(contract.model_json_schema(), ensure_ascii=False)
    instruction = system_prompt + prompts.JSON_SCHEMA_TEMPLATE.format(schema=schema)
    correction_reason = ""
    for attempt in range(2):
        correction = prompts.CORRECTION_TEMPLATE.format(reason=correction_reason) if correction_reason else ""
        response = client.chat.completions.create(
            model="deepseek-v4-flash", temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": instruction + correction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        )
        try:
            result = contract.model_validate_json(response.choices[0].message.content or "")
            if validator is not None:
                validator(result)
            return result
        except ValueError as exc:
            # Do not echo a malformed model response back as new instructions.
            correction_reason = json.dumps(exc.errors(include_input=False, include_url=False),
                                           ensure_ascii=False, default=str)[:600] if hasattr(exc, "errors") else str(exc)[:600]
            if attempt == 1:
                raise
            logger.warning("Model JSON validation failed; requesting one correction: %s", type(exc).__name__)
    raise RuntimeError("Model correction attempts exhausted")


def generate_question(state: InterviewState):
    package = request_json(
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


def get_question_rubric(state: InterviewState):
    """Old checkpoints have no rubric: generate one for the unchanged question."""
    stored = state.get("curr_rubric")
    if stored:
        return Rubric.model_validate(stored)
    return request_json(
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
        evaluation = request_json(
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


def route_interview(state:InterviewState):
    evaluation=state['curr_evaluation']
    interview_round=state['interview_round']
    score=evaluation['score']
    if interview_round > 5:
        return "end"
    elif score < 80:

        return "continue"

    elif score >=80:

        return "switch_topic"
def set_continue(state:InterviewState):
    return {"next_action":"continue"}
def update_interview_round(state:InterviewState):
    interview_round=state['interview_round']
    interview_round+=1
    return {"interview_round":interview_round}

def save_interview(state:InterviewState):
    curr_question=state['curr_question']
    interview_round=state['interview_round']
    curr_answer=state['curr_answer']
    evaluation=state['curr_evaluation']
    pre_data=list(state['prev_data'])
    Data={"round":interview_round,
          "question":curr_question,
          "answer":curr_answer,
          "rubric":state.get("curr_rubric", {}),
          "evaluation":evaluation
    }
    pre_data.append(Data)
    return {"prev_data":pre_data}

def switch_topic(state:InterviewState):
    candidate_analysis=state['candidate_analysis']
    prev_data=state['prev_data']
    curr_topic=state['curr_topic']
    prompt = prompts.TOPIC_TEMPLATE.format(
        candidate_analysis=candidate_analysis, prev_data=prev_data, curr_topic=curr_topic
    )
    response = client.chat.completions.create(
        model="deepseek-v4-flash",
        messages=[{"role": "system", "content": prompt}],
    )
    curr_topic=response.choices[0].message.content
    return {"curr_topic":curr_topic,"next_action":"switch_topic"}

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
    summary = request_json(
        prompts.REPORT_PROMPT,
        {"history": report_history, "backend_average_score": score},
        ReportSummary,
    )
    report = {"综合评分": score, **summary.model_dump()}
    return {"final_report": json.dumps(report, ensure_ascii=False)}


def analyze_pdf(file_path:str):
    pdf_data = []
    try:
        with open(file_path,"rb") as pdf_file:
            data=PdfReader(pdf_file)
            if data.is_encrypted:
                raise ValueError("简历PDF已加密,请上传未加密的文件")
            for page in data.pages:
                text=page.extract_text()
                pdf_data.append(text or "")
    except PdfReadError as e:
        raise ValueError("无法读取简历PDF,请检查文件是否损坏") from e
    candidate = "\n".join(pdf_data)
    if not candidate.strip():
        raise ValueError("简历中没有可读取的文字,请上传文字版PDF")
    return candidate


graph=StateGraph(InterviewState)
graph.add_node("分析面试者的简历与职位信息",analyze_candidate)
graph.add_node("生成面试问题",generate_question)
graph.add_node("评估回答质量",evaluate_answer)
graph.add_node("更新回答次数",update_interview_round)
graph.add_node("更新历史数据",save_interview)
graph.add_node("选择新技术方向",switch_topic)
graph.add_node("生成个人报告",generate_report)
graph.add_node("继续追问",set_continue)

graph.add_edge(START,"分析面试者的简历与职位信息")
graph.add_edge("分析面试者的简历与职位信息","生成面试问题")
graph.add_edge("生成面试问题","评估回答质量")
graph.add_edge("评估回答质量","更新历史数据")
graph.add_edge("更新历史数据","更新回答次数")
graph.add_conditional_edges("更新回答次数",route_interview,{"continue":"继续追问",
                                                                         "switch_topic":"选择新技术方向",
                                                                          "end":"生成个人报告"})
graph.add_edge("选择新技术方向","生成面试问题")
graph.add_edge("生成个人报告",END)
graph.add_edge("继续追问","生成面试问题")
conn=sqlite3.connect("interview_checkpoints.sqlite",check_same_thread=False)
memory=SqliteSaver(conn)
interview_graph=graph.compile(checkpointer=memory,
                              interrupt_before=["评估回答质量"])




