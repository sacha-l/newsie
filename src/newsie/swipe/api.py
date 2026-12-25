"""FastAPI routes for the France 2027 swipe labeling UI."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from newsie.config import get_settings
from newsie.swipe.cards import DECK_SIZE, SwipeCard, build_deck, load_topic_cards
from newsie.swipe.match import match_parties
from newsie.swipe.parties import FR_PARTIES
from newsie.swipe.repository import StanceTagStore, export_tags_for_engine, new_session_id

router = APIRouter(tags=["swipe"])


class TagIn(BaseModel):
    session_id: str = Field(min_length=1)
    card_id: str = Field(min_length=1)
    claim_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    target_kind: Literal["fact", "position"]
    stance: Literal["agree", "disagree"]
    topic_slug: str = "retraites"
    claim_text: str = ""
    target_text: str = ""
    position_id: str = ""
    position_label: str = ""


@lru_cache(maxsize=4)
def _cards() -> tuple[SwipeCard, ...]:
    return tuple(load_topic_cards())


def _store() -> StanceTagStore:
    return StanceTagStore(get_settings().database_url)


def _card_by_id(card_id: str) -> SwipeCard | None:
    for card in _cards():
        if card.id == card_id:
            return card
    return None


def mount_swipe(app: Any, templates: Jinja2Templates) -> None:
    """Register HTML + JSON routes on the main FastAPI app."""

    @router.get("/swipe", response_class=HTMLResponse)
    async def swipe_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "swipe.html",
            {
                "request": request,
                "deck_size": DECK_SIZE,
                "parties": [{"id": p.id, "name": p.name, "short": p.short} for p in FR_PARTIES],
            },
        )

    @router.get("/api/swipe/deck")
    async def get_deck(
        session_id: str | None = Query(None),
        offset: int = Query(0, ge=0),
        size: int = Query(DECK_SIZE, ge=1, le=14),
    ) -> dict[str, Any]:
        sid = session_id or new_session_id()
        store = _store()
        exclude = store.tagged_card_ids(sid)
        deck = build_deck(
            list(_cards()),
            session_id=sid,
            offset=offset,
            size=size,
            exclude_ids=exclude,
        )
        tagged = store.list_for_session(sid)
        return {
            "session_id": sid,
            "deck_size": size,
            "tagged_count": len(tagged),
            "cards": [c.to_dict() for c in deck],
            "parties": [{"id": p.id, "name": p.name, "short": p.short} for p in FR_PARTIES],
        }

    @router.post("/api/swipe/tags")
    async def post_tag(body: TagIn) -> dict[str, Any]:
        card = _card_by_id(body.card_id)
        # Prefer corpus text when the card is known (client may send a short preview).
        claim_text = card.claim_text if card else body.claim_text
        target_text = card.target_text if card else body.target_text
        position_id = (card.position_id if card else body.position_id) or body.position_id
        position_label = (
            card.position_label if card else body.position_label
        ) or body.position_label
        topic_slug = (card.topic_slug if card else body.topic_slug) or "retraites"
        try:
            tag = _store().save(
                claim_id=body.claim_id,
                target_id=body.target_id,
                target_kind=body.target_kind,
                stance=body.stance,
                session_id=body.session_id,
                topic_slug=topic_slug,
                claim_text=claim_text,
                target_text=target_text,
                position_id=position_id,
                position_label=position_label,
                card_id=body.card_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        tags = _store().list_for_session(body.session_id)
        payload: dict[str, Any] = {
            "tag": tag.to_dict(),
            "tagged_count": len(tags),
            "deck_complete": len(tags) > 0 and len(tags) % DECK_SIZE == 0,
        }
        if payload["deck_complete"]:
            # Match on the latest completed batch of 7.
            batch = tags[-DECK_SIZE:]
            payload["match"] = match_parties(
                batch, topic_slug=topic_slug, session_id=body.session_id
            ).to_dict()
        return payload

    @router.get("/api/swipe/tags")
    async def get_tags(
        session_id: str | None = Query(None),
        topic_slug: str | None = Query(None),
        export: bool = Query(False),
    ) -> dict[str, Any]:
        store = _store()
        if session_id:
            tags = store.list_for_session(session_id)
        else:
            tags = store.list_all(topic_slug=topic_slug)
        if export:
            return export_tags_for_engine(tags)
        return {"count": len(tags), "tags": [t.to_dict() for t in tags]}

    @router.get("/api/swipe/match")
    async def get_match(
        session_id: str = Query(..., min_length=1),
        topic_slug: str = Query("retraites"),
    ) -> dict[str, Any]:
        tags = _store().list_for_session(session_id)
        if len(tags) < DECK_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"need at least {DECK_SIZE} swipes, got {len(tags)}",
            )
        batch = tags[-DECK_SIZE:]
        return match_parties(batch, topic_slug=topic_slug, session_id=session_id).to_dict()

    app.include_router(router)
