"""管理简历保存、面试初始化和会话恢复，不依赖 HTTP 框架。"""
from pathlib import Path
from shutil import copyfileobj
from typing import BinaryIO
from uuid import uuid4

from .state import InterviewState


class SessionNotFound(Exception):
    """指定会话没有可恢复的检查点。"""


class InterviewService:
    def __init__(self, graph, upload_dir: Path):
        self.graph = graph
        self.upload_dir = upload_dir

    def start(self, resume: BinaryIO, job_description: str) -> dict:
        session_id = str(uuid4())
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = self.upload_dir / f"{session_id}.pdf"
        with pdf_path.open("wb") as target:
            copyfileobj(resume, target)

        initial_state: InterviewState = {
            "pdf_path": str(pdf_path),
            "job_description": job_description,
            "curr_question": "",
            "curr_answer": "",
            "curr_rubric": {},
            "interview_round": 1,
            "prev_data": [],
            "curr_evaluation": {},
            "candidate_analysis": "",
            "next_action": "",
            "curr_topic": "",
            "final_report": "",
        }
        config = {"configurable": {"thread_id": session_id}}
        result = self.graph.invoke(initial_state, config=config)
        return {"curr_question": result["curr_question"], "session_id": session_id}

    def answer(self, session_id: str, answer: str) -> dict:
        config = {"configurable": {"thread_id": session_id}}
        if not self.graph.get_state(config).values:
            raise SessionNotFound(session_id)
        self.graph.update_state(config, {"curr_answer": answer})
        result = self.graph.invoke(None, config=config)
        if result["final_report"]:
            return {"final_report": result["final_report"], "session_id": session_id}
        return {
            "curr_question": result["curr_question"],
            "session_id": session_id,
            "curr_evaluation": result["curr_evaluation"],
        }
