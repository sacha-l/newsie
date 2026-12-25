"""France 2027 swipe: deck, DB persistence, party match, FastAPI routes."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from newsie.config import get_settings
from newsie.swipe.cards import DECK_SIZE, build_deck, load_topic_cards
from newsie.swipe.match import match_parties
from newsie.swipe.parties import FR_PARTIES
from newsie.swipe.repository import StanceTag, StanceTagStore, export_tags_for_engine
from newsie.web.app import app

CORPUS = Path(__file__).resolve().parents[1] / "data" / "topics" / "fr" / "retraites.yaml"
client = TestClient(app)


@pytest.fixture()
def tag_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StanceTagStore:
    url = f"sqlite:///{tmp_path / 'swipe.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    store = StanceTagStore(url)
    from newsie.swipe import api as swipe_api

    monkeypatch.setattr(swipe_api, "_store", lambda: store)
    swipe_api._cards.cache_clear()
    yield store
    swipe_api._cards.cache_clear()
    get_settings.cache_clear()


def test_load_cards_from_french_yaml_without_db() -> None:
    cards = load_topic_cards(CORPUS)
    assert len(cards) >= DECK_SIZE
    assert any(c.target_kind == "fact" for c in cards)
    assert all(c.claim_text and c.target_text and c.position_id for c in cards)
    deck = build_deck(cards, session_id="sess-a", size=DECK_SIZE)
    assert len(deck) == DECK_SIZE
    # Same session+offset is stable.
    assert [c.id for c in deck] == [c.id for c in build_deck(cards, session_id="sess-a")]


def test_stance_tag_persists_and_exports(tag_store: StanceTagStore) -> None:
    tag = tag_store.save(
        claim_id="lfi#0",
        target_id="cor-2026#0",
        target_kind="fact",
        stance="agree",
        session_id="s1",
        topic_slug="retraites",
        claim_text="Revenir à 60 ans.",
        target_text="Déficit de 2,4 % du PIB.",
        position_id="baisser",
        position_label="Revenir à 60 ou 62 ans",
        card_id="card-1",
    )
    rows = tag_store.list_for_session("s1")
    assert len(rows) == 1
    assert rows[0].claim_id == tag.claim_id
    assert rows[0].stance == "agree"
    exported = export_tags_for_engine(rows)
    assert exported["format"] == "newsie.stance_tags.v1"
    assert exported["tags"][0]["target_id"] == "cor-2026#0"
    assert exported["tags"][0]["stance"] == "agree"


def test_party_match_prefers_left_on_baisser_agreements() -> None:
    tags = [
        StanceTag(
            id=f"t{i}",
            claim_id=f"c{i}",
            target_id="baisser",
            target_kind="position",
            stance="agree",
            session_id="m1",
            created_at=datetime.now(UTC),
            position_id="baisser",
            position_label="Revenir à 60 ou 62 ans",
            claim_text=f"extrait {i}",
        )
        for i in range(DECK_SIZE)
    ]
    result = match_parties(tags, topic_slug="retraites", session_id="m1")
    assert result.swipe_count == DECK_SIZE
    assert result.top.party_id in {"lfi", "pcf"}
    assert len(result.runners_up) == 3
    assert len(result.breakdown) == DECK_SIZE
    percents = [s.percent for s in result.all_scores]
    assert abs(sum(percents) - 100.0) < 0.5
    assert {p.id for p in FR_PARTIES} == {s.party_id for s in result.all_scores}


def test_party_match_relever_agreements_favor_centre_right() -> None:
    tags = [
        StanceTag(
            id=f"r{i}",
            claim_id=f"c{i}",
            target_id="relever",
            target_kind="position",
            stance="agree",
            session_id="m2",
            created_at=datetime.now(UTC),
            position_id="relever",
            position_label="Garder ou relever l'âge",
            claim_text="65 ans",
        )
        for i in range(DECK_SIZE)
    ]
    result = match_parties(tags)
    assert result.top.party_id in {"horizons", "lr", "reconquete", "modem"}


def test_api_deck_tag_match_flow(tag_store: StanceTagStore) -> None:
    deck = client.get("/api/swipe/deck")
    assert deck.status_code == 200
    body = deck.json()
    assert body["session_id"]
    assert len(body["cards"]) == DECK_SIZE
    assert body["parties"] and len(body["parties"]) == 10
    sid = body["session_id"]

    match_payload = None
    for i, card in enumerate(body["cards"]):
        # Alternate stances so matching still returns a full ranking.
        stance = "agree" if i % 2 == 0 else "disagree"
        r = client.post(
            "/api/swipe/tags",
            json={
                "session_id": sid,
                "card_id": card["id"],
                "claim_id": card["claim_id"],
                "target_id": card["target_id"],
                "target_kind": card["target_kind"],
                "stance": stance,
                "topic_slug": card["topic_slug"],
                "claim_text": card["claim_text"],
                "target_text": card["target_text"],
                "position_id": card["position_id"],
                "position_label": card["position_label"],
            },
        )
        assert r.status_code == 200, r.text
        payload = r.json()
        assert payload["tagged_count"] == i + 1
        if i + 1 == DECK_SIZE:
            assert payload["deck_complete"] is True
            assert payload["match"]["top"]["party_id"]
            match_payload = payload["match"]

    assert match_payload is not None
    tags = client.get("/api/swipe/tags", params={"session_id": sid, "export": True})
    assert tags.status_code == 200
    exported = tags.json()
    assert exported["count"] == DECK_SIZE
    assert exported["format"] == "newsie.stance_tags.v1"

    match = client.get("/api/swipe/match", params={"session_id": sid})
    assert match.status_code == 200
    assert match.json()["top"]["name"] == match_payload["top"]["name"]


def test_swipe_page_is_french() -> None:
    page = client.get("/swipe")
    assert page.status_code == 200
    assert "D’accord" in page.text or "D'accord" in page.text
    assert "Pas d’accord" in page.text or "Pas d'accord" in page.text
    assert "Continuer (+7 cartes)" in page.text
    assert "/api/swipe/deck" in page.text


def test_home_links_to_swipe() -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert 'href="/swipe"' in page.text
