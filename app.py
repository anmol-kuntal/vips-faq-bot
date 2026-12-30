import os
import re
import secrets
import sqlite3
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from google.genai import errors
from pydantic import BaseModel, Field, StrictBool

from bot import DirectoryAnswer, FALLBACK, EmptyResponseError, ModelTimeout, Turn, relevant_turns, topics as question_topics, web_answer
from event_log import event, request_id
from knowledge import KB, Source
from metrics import Metrics, Usage, usage
from rate_limit import MinuteLimiter
from response_cache import ResponseCache

STATIC_DIR = Path(__file__).parent / "static"

ask_limit = MinuteLimiter(int(os.getenv("ASK_LIMIT_PER_MINUTE", "10")))
answer_cache = ResponseCache(int(os.getenv("ANSWER_CACHE_TTL_SECONDS", "300")))
metrics = Metrics(path=os.getenv("METRICS_DB_PATH") or STATIC_DIR.parent / "data" / "metrics.sqlite3")
app = FastAPI(title="VIPS FAQ Bot")


@app.middleware("http")
async def log_ask(request: Request, call_next):
    if request.method != "POST" or request.url.path != "/ask":
        return await call_next(request)

    token = request_id.set(uuid4().hex)
    work = Usage()
    work_token = usage.set(work)
    start = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duration = (perf_counter() - start) * 1000
        cache = getattr(request.state, "cache", "skipped")
        try:
            await run_in_threadpool(metrics.record, status, cache, duration, work)
        except sqlite3.Error:
            event("metrics_write_failed")
        event("ask", status=status, cache=cache, duration_ms=round(duration, 2))
        usage.reset(work_token)
        request_id.reset(token)


def require_admin(credentials: HTTPBasicCredentials | None = Depends(HTTPBasic(auto_error=False))):
    password = os.getenv("DASHBOARD_PASSWORD")
    if not password:
        raise HTTPException(status_code=404)
    if (not credentials or credentials.username != "admin" or
            not secrets.compare_digest(credentials.password.encode(), password.encode())):
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": 'Basic realm="VIPS metrics"'})


PRIVATE = {"Cache-Control": "no-store", "X-Frame-Options": "DENY"}


@app.get("/dashboard", dependencies=[Depends(require_admin)], include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR.parent / "dashboard.html", headers=PRIVATE)


@app.get("/dashboard/data", dependencies=[Depends(require_admin)], include_in_schema=False)
def dashboard_data():
    try:
        return JSONResponse(metrics.snapshot(), headers=PRIVATE)
    except sqlite3.Error:
        event("dashboard_read_failed")
        raise HTTPException(status_code=503, detail="Dashboard data temporarily unavailable.",
                            headers={**PRIVATE, "Retry-After": "15"}) from None


class AskRequest(BaseModel):
    history: list[Turn] = Field(default_factory=list, max_length=3)
    question: str = Field(min_length=1, max_length=500)


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


class Feedback(BaseModel, extra="forbid"):
    token: str = Field(min_length=32, max_length=32)
    helpful: StrictBool | None


@app.post("/feedback", status_code=204)
def feedback(body: Feedback):
    try:
        accepted = metrics.finish_conversation(body.token, body.helpful)
    except sqlite3.Error:
        event("feedback_write_failed")
        raise HTTPException(status_code=503, detail="Feedback temporarily unavailable. Retry or skip.",
                            headers={"Cache-Control": "no-store", "Retry-After": "5"}) from None
    if not accepted:
        raise HTTPException(status_code=410, detail="Feedback is no longer available for this conversation.")


@app.get("/topics")
def topics():
    groups = {}
    for entry in KB.verified:
        groups.setdefault(entry.section, []).append(entry.question)
    return groups


@app.get("/facilities")
def facilities():
    # Unknown schedules are neither open nor closed.
    return {name: {"open": None, "message": "hours unconfirmed"} for name in ("Library", "Canteen")}


@app.get("/health")
def health():
    return {"status": "ok"}


def classify_reply(body, answer):
    """Return only fixed labels. Uncertainty can coexist with a useful answer."""
    if answer == "I can only help with questions about VIPS." or answer.endswith("?"):
        return None, None
    labels = question_topics(body.question)
    if not labels:
        for turn in reversed(relevant_turns(body.question, body.history)):
            labels = question_topics(turn.question)
            if labels:
                break
    topic = "multiple" if len(labels) > 1 else next(iter(labels), "other")
    text = answer.casefold().replace("’", "'")
    if text == FALLBACK.casefold():
        return topic, "unanswered"
    if re.search(r"\b(cannot confirm|can't confirm|unconfirmed|not listed|does not specify|(?:don't|do not) have (?:that )?information)\b", text):
        return topic, "uncertain"
    return topic, "other"


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request, response: Response):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be empty.")
    wait = ask_limit.retry_after(request.client.host if request.client else "unknown")
    if wait:
        raise HTTPException(
            status_code=429,
            detail=f"Too many questions. Try again in {wait} seconds.",
            headers={"Retry-After": str(wait)},
        )

    def load(text):
        request.state.cache = "miss" if answer_cache.ttl else "disabled"
        return web_answer(text)

    try:
        if body.history:
            request.state.cache = "skipped"
            result = web_answer(question, history=body.history)
        else:
            result = answer_cache.get_or_load(question, load)
        if not hasattr(request.state, "cache"):
            request.state.cache = "hit"
        sources = (result.directories if isinstance(result, DirectoryAnswer)
                   else [s for s in KB.sources() if s.id in result.source_ids])
        response.headers["Cache-Control"] = "no-store"
        try:
            response.headers["X-Conversation-Token"] = metrics.conversation_token(
                request.headers.get("X-Conversation-Token")
            )
        except sqlite3.Error:
            event("feedback_token_unavailable")
        if work := usage.get():
            work.topic, work.outcome = classify_reply(body, result.answer.strip())
        return AskResponse(answer=result.answer, sources=sources)
    except EmptyResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except (ModelTimeout, httpx.TimeoutException):
        raise HTTPException(status_code=504, detail="The AI service took too long. Please try again.")
    except (errors.APIError, httpx.TransportError):
        raise HTTPException(status_code=503, detail="The AI service is busy. Please try again in a moment.")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")