"""Party match from stance tags: transparent scoring over the 10 French parties."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from newsie.swipe.parties import FR_PARTIES, PARTY_BY_ID, party_weights
from newsie.swipe.repository import StanceTag


@dataclass(frozen=True)
class PartyScore:
    party_id: str
    name: str
    short: str
    score: float
    percent: float


@dataclass(frozen=True)
class SwipeBreakdown:
    claim_id: str
    claim_text: str
    target_id: str
    target_kind: str
    stance: str
    position_id: str
    position_label: str
    boosted: tuple[str, ...]


@dataclass(frozen=True)
class PartyMatch:
    topic_slug: str
    session_id: str
    swipe_count: int
    top: PartyScore
    runners_up: tuple[PartyScore, ...]
    all_scores: tuple[PartyScore, ...]
    breakdown: tuple[SwipeBreakdown, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_slug": self.topic_slug,
            "session_id": self.session_id,
            "swipe_count": self.swipe_count,
            "top": asdict(self.top),
            "runners_up": [asdict(r) for r in self.runners_up],
            "all_scores": [asdict(s) for s in self.all_scores],
            "breakdown": [asdict(b) for b in self.breakdown],
        }


def _position_label(tags: list[StanceTag], position_id: str) -> str:
    for tag in tags:
        if tag.position_id == position_id and tag.position_label:
            return tag.position_label
    return position_id


def match_parties(
    tags: list[StanceTag],
    *,
    topic_slug: str = "retraites",
    session_id: str = "",
) -> PartyMatch:
    """Score parties from agree/disagree swipes against position affinities."""
    if not tags:
        raise ValueError("need at least one swipe tag to match parties")
    weights = party_weights(topic_slug)
    raw: dict[str, float] = {p.id: 0.0 for p in FR_PARTIES}
    breakdown: list[SwipeBreakdown] = []

    for tag in tags:
        pos = tag.position_id
        if not pos:
            continue
        boosted: list[str] = []
        for party in FR_PARTIES:
            alignment = weights[party.id].get(pos, 0.0)
            # Agree: reward parties that hold this position. Disagree: reward the inverse.
            delta = alignment if tag.stance == "agree" else (1.0 - alignment)
            raw[party.id] += delta
            if delta >= 0.55:
                boosted.append(party.short)
        breakdown.append(
            SwipeBreakdown(
                claim_id=tag.claim_id,
                claim_text=tag.claim_text,
                target_id=tag.target_id,
                target_kind=tag.target_kind,
                stance=tag.stance,
                position_id=pos,
                position_label=tag.position_label or _position_label(tags, pos),
                boosted=tuple(boosted[:4]),
            )
        )

    total = sum(raw.values())
    if total <= 0:
        # Uniform fallback if every tag lacked a position_id.
        equal = 100.0 / len(FR_PARTIES)
        scores = tuple(
            PartyScore(p.id, p.name, p.short, 1.0, round(equal, 1)) for p in FR_PARTIES
        )
    else:
        ranked = sorted(raw.items(), key=lambda kv: (-kv[1], kv[0]))
        scores = tuple(
            PartyScore(
                party_id=pid,
                name=PARTY_BY_ID[pid].name,
                short=PARTY_BY_ID[pid].short,
                score=round(score, 4),
                percent=round(100.0 * score / total, 1),
            )
            for pid, score in ranked
        )

    top = scores[0]
    runners = scores[1:4]
    sid = session_id or (tags[0].session_id if tags else "")
    return PartyMatch(
        topic_slug=topic_slug,
        session_id=sid,
        swipe_count=len(tags),
        top=top,
        runners_up=runners,
        all_scores=scores,
        breakdown=tuple(breakdown),
    )
