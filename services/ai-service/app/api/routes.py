"""HTTP routes for the AI intelligence vertical slice."""

from __future__ import annotations

from typing import Annotated

import jwt as pyjwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import AIDependencies, get_ai
from app.domain.exceptions import (
    AIDependencyError,
    AssetNotFoundError,
    DocSupportError,
    ForbiddenError,
    LLMProviderError,
    ProviderNotConfiguredError,
    ProviderTaskError,
)
from app.services.auth import Actor, bearer_token
from app.services.rag_service import ProviderNotReadyError

router = APIRouter()


class AskBody(BaseModel):
    asset_id: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=2000)


class IndexBody(BaseModel):
    asset_id: str = Field(min_length=1, max_length=200)


def _map_domain_error(app: Exception) -> HTTPException:
    mapping: tuple[tuple[type[Exception] | tuple[type[Exception], ...], int], ...] = (
        (AssetNotFoundError, 404),
        (ForbiddenError, 403),
        (DocSupportError, 400),
        (ProviderNotReadyError, 409),
        (ProviderNotConfiguredError, 503),
        ((AIDependencyError, ProviderTaskError, LLMProviderError), 502),
    )
    for types, code in mapping:
        if isinstance(app, types):
            return HTTPException(status_code=code, detail=str(app))
    return HTTPException(status_code=500, detail="Internal AI service error")


def _auth(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> tuple[Actor, str]:
    ai = get_ai(request)
    token = bearer_token(authorization)
    try:
        actor = ai.actor_from(token)
    except pyjwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token") from None
    return actor, token


Ai = Annotated[AIDependencies, Depends(get_ai)]
Auth = Annotated[tuple[Actor, str], Depends(_auth)]


@router.get("/version")
async def version() -> dict[str, str]:
    return {"service": "ai-service", "version": "0.4.0"}


@router.get("/api/ai/status/{asset_id}")
async def get_ai_status(asset_id: str, ai: Ai, auth: Auth) -> dict[str, object]:
    _actor, _token = auth  # authorization already checked
    return ai.statuses.get(asset_id).to_dict()


@router.get("/api/ai/status")
async def list_ai_status(ai: Ai, auth: Auth) -> dict[str, object]:
    _actor, _token = auth
    return {"assets": [record.to_dict() for record in ai.statuses.records()]}


@router.post("/api/ai/index")
async def index_document(body: IndexBody, ai: Ai, auth: Auth) -> dict[str, object]:
    actor, token = auth
    try:
        await ai.rag().index_document(asset_id=body.asset_id, actor=actor, bearer=token)
    except Exception as exc:
        raise _map_domain_error(exc) from exc
    record = ai.statuses.get(body.asset_id).to_dict()
    record["message"] = f"Indexing finished for {body.asset_id}"
    return record


@router.post("/api/ai/query")
async def ask_question(body: AskBody, ai: Ai, auth: Auth) -> dict[str, object]:
    actor, token = auth
    try:
        answer = await ai.rag().ask(
            asset_id=body.asset_id, question=body.question, actor=actor, bearer=token
        )
    except Exception as exc:
        raise _map_domain_error(exc) from exc
    return answer.to_dict()


@router.post("/api/ai/summarize")
async def summarize_document(body: IndexBody, ai: Ai, auth: Auth) -> dict[str, object]:
    actor, token = auth
    try:
        summary = await ai.rag().summarize(asset_id=body.asset_id, actor=actor, bearer=token)
    except Exception as exc:
        raise _map_domain_error(exc) from exc
    return summary.to_dict()
