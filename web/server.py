"""
传统网页服务：FastAPI 提供静态页 + 异步任务 API。

启动（项目根目录）:
  uvicorn web.server:app --host 127.0.0.1 --port 8080
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from research.pipeline import run_smart_research

STATIC_DIR = Path(__file__).resolve().parent / "static"

# job_id -> 状态与结果（单机内存；生产应换 Redis 等）
_jobs: dict[str, dict] = {}
_job_lock = asyncio.Lock()


class StartBody(BaseModel):
    topic: str = Field(..., min_length=1, max_length=8000)
    provider: Literal["openai", "anthropic", "minimax"] = "openai"
    verbose_tools: bool = False


def create_app() -> FastAPI:
    app = FastAPI(title="智能科研助手", version="1.0")

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.post("/api/research/start")
    async def research_start(body: StartBody) -> dict:
        job_id = uuid.uuid4().hex

        async def run() -> None:
            async with _job_lock:
                _jobs[job_id] = {"status": "running"}
            try:
                buf = StringIO()

                def _run() -> None:
                    if body.verbose_tools:
                        with redirect_stdout(buf):
                            return run_smart_research(
                                body.topic.strip(),
                                body.provider,
                                verbose_tools=True,
                            )
                    return run_smart_research(
                        body.topic.strip(),
                        body.provider,
                        verbose_tools=False,
                    )

                result = await asyncio.to_thread(_run)
                tool_log = buf.getvalue() if body.verbose_tools else ""

                async with _job_lock:
                    if result.error:
                        _jobs[job_id] = {"status": "error", "message": result.error}
                    else:
                        _jobs[job_id] = {
                            "status": "done",
                            "agent_summary": result.agent_summary,
                            "report": result.report,
                            "indexed": result.store.summary_for_agent(),
                            "tool_log": tool_log,
                        }
            except Exception as e:
                async with _job_lock:
                    _jobs[job_id] = {"status": "error", "message": str(e)}

        asyncio.create_task(run())
        return {"job_id": job_id}

    @app.get("/api/research/status/{job_id}")
    async def research_status(job_id: str) -> dict:
        async with _job_lock:
            row = _jobs.get(job_id)
        if not row:
            raise HTTPException(status_code=404, detail="任务不存在或已过期")
        return row

    return app


app = create_app()
