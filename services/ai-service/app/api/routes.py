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
from app.domain.models import AIStatusRecord
from app.services.auth import RESERVED_ROLES, Actor, bearer_token
from app.services.rag_service import ProviderNotReadyError

router = APIRouter()


class AskBody(BaseModel):
    asset_id: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=2000)


class IndexBody(BaseModel):
    asset_id: str = Field(min_length=1, max_length=200)


def _map_domain_error(app: Exception) -> HTTPException:
    if isinstance(app, DocSupportError):
        return HTTPException(
            status_code=400,
            detail=str(app) or "This file type is not supported for AI intelligence.",
        )
    mapping: tuple[tuple[type[Exception] | tuple[type[Exception], ...], int, str], ...] = (
        (AssetNotFoundError, 404, "document not found"),
        (ForbiddenError, 403, "You may not access another user's document."),
        (ProviderNotReadyError, 409, "This document has not been indexed yet."),
        (ProviderNotConfiguredError, 503, "AI provider is not configured"),
        (
            (AIDependencyError, ProviderTaskError, LLMProviderError),
            502,
            "AI service dependency failed",
        ),
    )
    for types, code, detail in mapping:
        if isinstance(app, types):
            return HTTPException(status_code=code, detail=detail)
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
    actor, token = auth
    try:
        allowed = await ai.can_access(asset_id=asset_id, actor=actor, bearer=token)
    except Exception as exc:
        raise _map_domain_error(exc) from exc
    if not allowed:
        raise HTTPException(status_code=403, detail="You may not access another user's document.")
    return ai.statuses.get(asset_id).to_dict()


@router.get("/api/ai/status")
async def list_ai_status(ai: Ai, auth: Auth) -> dict[str, object]:
    actor, token = auth
    records = ai.statuses.records()
    if actor.role not in RESERVED_ROLES:
        accessible_records: list[AIStatusRecord] = []
        for record in records:
            try:
                if await ai.can_access(asset_id=record.asset_id, actor=actor, bearer=token):
                    accessible_records.append(record)
            except Exception as exc:
                raise _map_domain_error(exc) from exc
        records = accessible_records
    return {"assets": [record.to_dict() for record in records]}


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
