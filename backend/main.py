"""FastAPI 入口，负责注册路由和管理面试服务的生命周期。"""
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.sqlite import SqliteSaver

from backend.api.interview import router
from backend.services.interview_service.graph import build_graph
from backend.services.interview_service.session import InterviewService

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(app: FastAPI):
    database = ROOT / "interview_checkpoints.sqlite"
    with closing(sqlite3.connect(database, check_same_thread=False)) as conn:
        graph = build_graph(SqliteSaver(conn))
        app.state.interviews = InterviewService(graph, ROOT / "uploads")
        yield


app = FastAPI(
    title="AI Interview Agent API",
    description="智能面试系统接口",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4000", "http://127.0.0.1:4000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
