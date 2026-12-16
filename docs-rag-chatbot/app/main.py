"""FastAPI app: /chat, a follow-up inbox, and the one-file chat widget."""

from __future__ import annotations

import json
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from app.answer import ProviderError, answer_question
from app.config import get_settings
from app.engine import open_or_build

logger = logging.getLogger(__name__)

WIDGET = Path(__file__).resolve().parents[1] / "static" / "chat-widget.html"
_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class FollowUpRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    question: str = Field(min_length=1, max_length=2000)
    note: str = Field(default="", max_length=2000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logger.info(
        "Indexing documents from %s with embeddings=%s llm=%s",
        settings.docs_dir,
        settings.embeddings_provider,
        settings.llm_provider,
    )
    app.state.index = open_or_build(settings)
    logger.info("Ready, %s passages", len(app.state.index.chunks))
    yield


app = FastAPI(title="Lumenfield Studio help", version="0.1.0", lifespan=lifespan)

_settings_for_cors = None
try:
    _settings_for_cors = get_settings()
except RuntimeError:
    _settings_for_cors = None

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings_for_cors.cors_origins) if _settings_for_cors else ["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
@app.get("/chat-widget.html")
def widget() -> FileResponse:
    if not WIDGET.is_file():
        raise HTTPException(status_code=500, detail="The chat widget file is missing.")
    return FileResponse(WIDGET, media_type="text/html; charset=utf-8")


@app.get("/health")
def health() -> dict[str, object]:
    settings = get_settings()
    index = getattr(app.state, "index", None)
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "embeddings_provider": settings.embeddings_provider,
        "chunks": 0 if index is None else len(index.chunks),
    }


@app.post("/chat")
def chat(body: ChatRequest, request: Request) -> JSONResponse:
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Ask a question about the help centre.")
    settings = get_settings()
    try:
        result = answer_question(message, request.app.state.index, settings)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return JSONResponse(result.as_dict())


@app.post("/followup")
def followup(body: FollowUpRequest) -> dict[str, object]:
    email = body.email.strip()
    if _EMAIL.fullmatch(email) is None:
        raise HTTPException(status_code=422, detail="Enter a normal email address.")
    settings = get_settings()
    settings.followups_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "email": email,
        "question": body.question.strip(),
        "note": body.note.strip(),
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }
    with settings.followups_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    logger.info("Stored a follow-up request")
    return {
        "ok": True,
        "message": "Saved. This demo stores the request locally. It does not send email.",
    }
