"""PKM AI API"""
import os
from functools import lru_cache

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="PKM AI")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@lru_cache(maxsize=1)
def get_pipeline():
    """Built on the first /ask, not at startup, so /health and the tests never touch the cloud."""
    from .clients import load_chunks, make_functions
    from .rag import Pipeline
    return Pipeline(load_chunks(), *make_functions())


@app.get("/health")
def health():
    # Only report whether the secret was loaded, never its value
    return {"status": "ok", "secret_loaded": bool(os.environ.get("DEMO_SECRET"))}


@app.post("/ask")
def ask(req: AskRequest):
    return get_pipeline().ask(req.question.strip())
