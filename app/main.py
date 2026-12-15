"""PKM AI API"""
import os
from functools import lru_cache

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .auth import OwnerOnly

app = FastAPI(title="PKM AI")

# Browsers may only call /ask from these origins (comma-separated), e.g. the portfolio site.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()],
    allow_methods=["POST"],
    allow_headers=["Authorization", "Content-Type"],
)

owner_only = OwnerOnly()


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
def ask(req: AskRequest, user: dict = Depends(owner_only)):
    return get_pipeline().ask(req.question.strip())
