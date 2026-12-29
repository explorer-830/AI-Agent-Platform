"""接口层共用的异常处理。"""
import logging
from contextlib import contextmanager

from fastapi import HTTPException
from openai import APITimeoutError

logger = logging.getLogger(__name__)


@contextmanager
def handle_api_errors(detail: str):
    """保留业务 HTTP 错误，记录意外异常并向客户端返回指定提示。"""
    try:
        yield
    except HTTPException:
        raise
    except APITimeoutError as exc:
        logger.exception("模型请求超时")
        raise HTTPException(status_code=504, detail="模型请求超时,请稍后重试") from exc
    except Exception as exc:
        logger.exception("%s", detail)
        raise HTTPException(status_code=500, detail=detail) from exc
