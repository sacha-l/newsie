"""Build swipe decks from the French topic corpus (YAML → tracing engine).

Works offline with no DB rows: cards come from claim↔fact links (and claim↔position
fallbacks) so a fresh SQLite install still serves a full 7-card deck.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from newsie.tracing import load_corpus, trace
from newsie.tracing.model import TopicTrace

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TOPIC = ROOT / "data" / "topics" / "fr" / "retraites.yaml"
DECK_SIZE = 7
TargetKind = Literal["fact", "position"]


@dataclass(frozen=True)
class SwipeCard:
    id: str
    claim_id: str
    claim_text: str
    claim_speaker: str
    target_id: str
    target_kind: TargetKind
    target_text: str
    position_id: str
    position_label: str
    topic_slug: str
    source_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _card_id(claim_id: str, target_kind: str, target_id: str) -> str:
    raw = f"{claim_id}|{target_kind}|{target_id}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def cards_from_trace(traced: TopicTrace) -> list[SwipeCard]:
    """One labeling card per claim↔root link, plus claim↔position when useful."""
    corpus = traced.corpus
    pos_label = {p.id: p.label for p in corpus.positions}
    claims = {c.id: c for c in traced.claims}
    roots = {r.id: r for r in traced.roots}
    cards: list[SwipeCard] = []
    seen: set[str] = set()

    for link in traced.links:
        claim = claims.get(link.claim_id)
        root = roots.get(link.root_id)
        if claim is None or root is None:
            continue
        cid = _card_id(claim.id, "fact", root.id)
        if cid in seen:
            continue
        seen.add(cid)
        cards.append(
            SwipeCard(
                id=cid,
                claim_id=claim.id,
                claim_text=claim.sentence.text,
                claim_speaker=claim.speaker.speaker,
                target_id=root.id,
                target_kind="fact",
                target_text=root.sentence.text,
                position_id=claim.position_id,
                position_label=pos_label.get(claim.position_id, claim.position_id),
                topic_slug=corpus.slug,
                source_url=claim.speaker.url,
            )
        )

    # Position cards: ask whether the excerpt supports the spectrum position itself.
    for claim in traced.claims:
        cid = _card_id(claim.id, "position", claim.position_id)
        if cid in seen:
            continue
        # Prefer claims that already have a fact card; add position cards to fill the deck.
        if len(cards) >= DECK_SIZE * 3:
            break
        seen.add(cid)
        cards.append(
            SwipeCard(
                id=cid,
                claim_id=claim.id,
                claim_text=claim.sentence.text,
                claim_speaker=claim.speaker.speaker,
                target_id=claim.position_id,
                target_kind="position",
                target_text=pos_label.get(claim.position_id, claim.position_id),
                position_id=claim.position_id,
                position_label=pos_label.get(claim.position_id, claim.position_id),
                topic_slug=corpus.slug,
                source_url=claim.speaker.url,
            )
        )

    if not cards:
        raise ValueError(f"no swipe cards for topic {corpus.slug!r}")
    return cards


def load_topic_cards(path: str | Path | None = None) -> list[SwipeCard]:
    corpus_path = Path(path) if path else DEFAULT_TOPIC
    return cards_from_trace(trace(load_corpus(corpus_path)))


def build_deck(
    cards: list[SwipeCard],
    *,
    session_id: str,
    offset: int = 0,
    size: int = DECK_SIZE,
    exclude_ids: frozenset[str] | set[str] | None = None,
) -> list[SwipeCard]:
    """Deterministic 7-card deck for a session, skipping already-tagged cards."""
    if size < 1:
        raise ValueError("deck size must be >= 1")
    skip = exclude_ids or frozenset()
    pool = [c for c in cards if c.id not in skip]
    if not pool:
        pool = list(cards)
    # Rotate by a stable hash of the session so Continuer (+7) advances the window.
    seed = int(hashlib.sha1(f"{session_id}:{offset}".encode()).hexdigest()[:8], 16)
    start = seed % len(pool)
    rotated = pool[start:] + pool[:start]
    # Prefer fact-target cards first for engine labeling quality.
    facts = [c for c in rotated if c.target_kind == "fact"]
    positions = [c for c in rotated if c.target_kind == "position"]
    ordered = facts + positions
    out: list[SwipeCard] = []
    used: set[str] = set()
    for card in ordered:
        if card.id in used:
            continue
        out.append(card)
        used.add(card.id)
        if len(out) >= size:
            break
    # If the corpus is tiny, wrap until we fill the deck.
    while len(out) < size:
        card = ordered[len(out) % len(ordered)]
        out.append(card)
    return out
