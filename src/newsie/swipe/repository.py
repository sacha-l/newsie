"""Persist and export engine-ready stance tags (SQLite / Postgres via SQLAlchemy)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from newsie.db import StanceTagRow, init_db, new_id

Stance = Literal["agree", "disagree"]
TargetKind = Literal["fact", "position"]


@dataclass(frozen=True)
class StanceTag:
    id: str
    claim_id: str
    target_id: str
    target_kind: TargetKind
    stance: Stance
    session_id: str
    created_at: datetime
    topic_slug: str = "retraites"
    claim_text: str = ""
    target_text: str = ""
    position_id: str = ""
    position_label: str = ""
    card_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["created_at"] = self.created_at.isoformat()
        return data


def export_tags_for_engine(tags: list[StanceTag]) -> dict[str, Any]:
    """Format consumed by the tracing engine / labeling pipeline."""
    return {
        "format": "newsie.stance_tags.v1",
        "count": len(tags),
        "tags": [
            {
                "id": t.id,
                "claim_id": t.claim_id,
                "target_id": t.target_id,
                "target_kind": t.target_kind,
                "stance": t.stance,
                "session_id": t.session_id,
                "topic_slug": t.topic_slug,
                "position_id": t.position_id,
                "created_at": t.created_at.isoformat(),
            }
            for t in tags
        ],
    }


class StanceTagStore:
    """Thin repository over StanceTagRow. Compatible with a fresh SQLite file."""

    def __init__(self, database_url: str) -> None:
        self._Session: sessionmaker[Session] = init_db(database_url)

    def _session(self) -> Session:
        return self._Session()

    def save(
        self,
        *,
        claim_id: str,
        target_id: str,
        target_kind: TargetKind,
        stance: Stance,
        session_id: str,
        topic_slug: str = "retraites",
        claim_text: str = "",
        target_text: str = "",
        position_id: str = "",
        position_label: str = "",
        card_id: str = "",
        tag_id: str | None = None,
        created_at: datetime | None = None,
    ) -> StanceTag:
        if stance not in ("agree", "disagree"):
            raise ValueError(f"invalid stance {stance!r}")
        if target_kind not in ("fact", "position"):
            raise ValueError(f"invalid target_kind {target_kind!r}")
        if not session_id.strip():
            raise ValueError("session_id is required")
        row_id = tag_id or new_id()
        when = created_at or datetime.now(UTC)
        with self._session() as s:
            row = StanceTagRow(
                id=row_id,
                claim_id=claim_id,
                target_id=target_id,
                target_kind=target_kind,
                stance=stance,
                session_id=session_id,
                topic_slug=topic_slug,
                claim_text=claim_text,
                target_text=target_text,
                position_id=position_id,
                position_label=position_label,
                card_id=card_id or "",
                created_at=when,
            )
            s.merge(row)
            s.commit()
        return StanceTag(
            id=row_id,
            claim_id=claim_id,
            target_id=target_id,
            target_kind=target_kind,
            stance=stance,
            session_id=session_id,
            created_at=when,
            topic_slug=topic_slug,
            claim_text=claim_text,
            target_text=target_text,
            position_id=position_id,
            position_label=position_label,
            card_id=card_id or "",
        )

    def list_for_session(self, session_id: str) -> list[StanceTag]:
        with self._session() as s:
            rows = s.scalars(
                select(StanceTagRow)
                .where(StanceTagRow.session_id == session_id)
                .order_by(StanceTagRow.created_at.asc(), StanceTagRow.id.asc())
            ).all()
            return [self._to_tag(r) for r in rows]

    def list_all(self, *, topic_slug: str | None = None, limit: int = 500) -> list[StanceTag]:
        with self._session() as s:
            q = select(StanceTagRow).order_by(
                StanceTagRow.created_at.desc(), StanceTagRow.id.desc()
            )
            if topic_slug:
                q = q.where(StanceTagRow.topic_slug == topic_slug)
            rows = s.scalars(q.limit(limit)).all()
            return [self._to_tag(r) for r in rows]

    def tagged_card_ids(self, session_id: str) -> set[str]:
        return {t.card_id for t in self.list_for_session(session_id) if t.card_id}

    @staticmethod
    def _to_tag(row: StanceTagRow) -> StanceTag:
        return StanceTag(
            id=row.id,
            claim_id=row.claim_id,
            target_id=row.target_id,
            target_kind=row.target_kind,  # type: ignore[arg-type]
            stance=row.stance,  # type: ignore[arg-type]
            session_id=row.session_id,
            created_at=row.created_at,
            topic_slug=row.topic_slug,
            claim_text=row.claim_text,
            target_text=row.target_text,
            position_id=row.position_id,
            position_label=row.position_label,
            card_id=row.card_id,
        )


def new_session_id() -> str:
    return str(uuid4())
