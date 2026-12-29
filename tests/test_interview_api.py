"""使用临时 SQLite 和模拟模型，验证前端实际使用的接口。"""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main
from backend.clients import llm_client
from backend.services.interview_service.scoring import QuestionPackage


class InterviewApiTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(main, "ROOT", self.root))
        self.enterContext(patch.object(llm_client, "get_client", side_effect=AssertionError))

    def test_home_missing_session_and_validation(self):
        with TestClient(main.app) as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.post("/interview/start").status_code, 422)
            response = client.post("/interview/answer", json={
                "session_id": "missing", "curr_answer": "test",
            })
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()["detail"], "面试会话不存在,请重新开始")

    def test_start_then_answer_after_restart(self):
        question = QuestionPackage.model_validate({
            "question": "如何恢复检查点？",
            "rubric": {
                "requirements": [{"id": "r1", "description": "说明恢复流程"}],
                "reference_approaches": [],
                "error_criteria": [],
            },
        })
        self.enterContext(patch(
            "backend.services.interview_service.nodes.analyze_candidate.analyze_pdf",
            return_value="模拟简历",
        ))
        self.enterContext(patch.object(llm_client, "request_text", return_value="测试"))
        self.enterContext(patch.object(llm_client, "request_json", return_value=question))
        with TestClient(main.app) as client:
            response = client.post(
                "/interview/start", data={"job_description": "开发"},
                files={"file": ("resume.pdf", b"resume", "application/pdf")},
            )
            self.assertEqual(response.status_code, 200)
            sid = response.json()["session_id"]
            self.assertEqual(response.json()["curr_question"], question.question)
            self.assertEqual((self.root / "uploads" / f"{sid}.pdf").read_bytes(), b"resume")

        with TestClient(main.app) as client:
            response = client.post("/interview/answer", json={
                "session_id": sid, "curr_answer": " ",
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["session_id"], sid)
            self.assertEqual(response.json()["curr_evaluation"]["score"], 0)
            self.assertIn("curr_question", response.json())
