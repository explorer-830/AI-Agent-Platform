"""面试接口，负责参数校验和 HTTP 错误映射。"""
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.services.interview_service.session import InterviewService, SessionNotFound
from backend.utils.api_errors import handle_api_errors

router = APIRouter()


class AnswerRequest(BaseModel):
    session_id: str
    curr_answer: str


def get_service(request: Request) -> InterviewService:
    return request.app.state.interviews


@router.get("/")
def home():
    return {"message": "智能面试系统启动成功"}


@router.post("/interview/start")
def upload_file(
    file: UploadFile = File(...),
    job_description: str = Form(...),
    service: InterviewService = Depends(get_service),
):
    with handle_api_errors("开始面试失败,请稍后重试"):
        return service.start(file.file, job_description)


@router.post("/interview/answer")
def submit_answer(answer: AnswerRequest, service: InterviewService = Depends(get_service)):
    with handle_api_errors("处理面试回答时发生错误"):
        try:
            return service.answer(answer.session_id, answer.curr_answer)
        except SessionNotFound as exc:
            raise HTTPException(status_code=404, detail="面试会话不存在,请重新开始") from exc
