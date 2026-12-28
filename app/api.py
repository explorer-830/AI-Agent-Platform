
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import logging
import uuid
from app.utils.api_errors import handle_api_errors
from app.main import interview_graph
from pydantic import BaseModel
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Interview Agent API",
    description="智能面试系统接口",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4000",
        "http://127.0.0.1:4000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
class AnswerRequest(BaseModel):
    session_id: str
    curr_answer:str
@app.get("/")
def home():
    return {"message": "智能面试系统启动成功"}
@app.post("/interview/start")
async def upload_file(file: UploadFile = File(...),job_description:str=Form(...)):
    with handle_api_errors("开始面试失败,请稍后重试"):
        session_id = str(uuid.uuid4())
        os.makedirs("uploads", exist_ok=True)
        pdf_path = f"uploads/{session_id}.pdf"
        content = await file.read()
        with open(pdf_path, "wb") as f:
            f.write(content)
        initial_state = {"pdf_path": pdf_path,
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
                         "final_report": ""}
        config={"configurable":{"thread_id":session_id}}
        result = interview_graph.invoke(initial_state,config=config)

        return {"curr_question":result["curr_question"],
                "session_id":session_id,}


@app.post("/interview/answer")
def submit_answer(answer: AnswerRequest):
    session_id=answer.session_id
    curr_answer=answer.curr_answer
    config={"configurable":{"thread_id":session_id}}

    with handle_api_errors("处理面试回答时发生错误"):
        state = interview_graph.get_state(config)
        if not state.values:
            raise HTTPException(status_code=404,detail="面试会话不存在,请重新开始")
        interview_graph.update_state(config,{"curr_answer":curr_answer})

        logger.debug("收到的session_id: %s", session_id)
        logger.debug("下一节点: %s", state.next)
        result=interview_graph.invoke(None,config=config)
        if result["final_report"]:
            return{"final_report":result["final_report"],"session_id":session_id}
        else:
            return {"curr_question":result["curr_question"],
                "session_id":session_id,"curr_evaluation":result["curr_evaluation"]}
