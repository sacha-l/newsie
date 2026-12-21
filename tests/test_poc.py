"""The combined POC: French registry, social feeds, coverage gate, live-fed tracing."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from newsie.config import Settings
from newsie.domain import SourceTier, Spectrum
from newsie.embeddings import LexicalEmbeddingProvider
from newsie.events import same_event_text
from newsie.poc import GATE_ORIGINS, run_poc, summary, write_site
from newsie.social_feeds import (
    collect_social,
    is_political,
    link_posts,
    posts_from_reddit,
    posts_from_x,
)
from newsie.sources import load_live_sources, seed_path

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def _settings() -> Settings:
    return Settings(_env_file=None, openai_api_key=None)  # type: ignore[call-arg]


# ---------------------------------------------------------------- registry


def test_french_registry_covers_the_spectrum_and_every_party() -> None:
    sources = load_live_sources(edition="fr")
    ids = [s.id for s in sources]
    assert len(ids) == len(set(ids))
    assert len(sources) >= 50
    tiers = {s.tier for s in sources}
    assert {SourceTier.REPORTING, SourceTier.OPINION, SourceTier.OFFICIAL} <= tiers
    reporting = {s.spectrum for s in sources if s.tier == SourceTier.REPORTING}
    for position in (
        Spectrum.LEFT,
        Spectrum.CENTRE_LEFT,
        Spectrum.CENTRE,
        Spectrum.CENTRE_RIGHT,
        Spectrum.RIGHT,
    ):
        assert position in reporting, position
    parties = {s.id for s in sources if s.spectrum == Spectrum.PARTY}
    assert {
        "lfi",
        "pcf",
        "ps",
        "ecologistes",
        "renaissance",
        "modem",
        "horizons",
        "lr",
        "rn",
        "reconquete",
    } <= parties
    for s in sources:
        assert s.language == "fr"
        assert s.spectrum_basis, s.id
        assert s.feed_url and s.feed_url.startswith("https://"), s.id


def test_unknown_edition_fails_loudly() -> None:
    try:
        seed_path("xx")
    except ValueError as exc:
        assert "unknown edition" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")


def test_lexical_embeddings_bring_same_event_articles_together() -> None:
    emb = LexicalEmbeddingProvider(dim=256)
    a, b, c = emb.embed(
        [
            "Retraites : l'Assemblée débat de l'âge de départ",
            "Âge de départ à la retraite : les députés rouvrent le débat à l'Assemblée",
            "Marseille : la métropole présente son plan de tramway",
        ]
    )

    def cos(x: list[float], y: list[float]) -> float:
        return sum(i * j for i, j in zip(x, y, strict=True))

    assert cos(a, b) > 0.4 > cos(a, c)


def test_french_event_join_needs_shared_words() -> None:
    assert same_event_text(
        "Retraites : l'Assemblée débat de l'âge de départ après la suspension",
        "Âge de départ : l'Assemblée relance le débat sur les retraites après la suspension",
    )
    assert not same_event_text(
        "Retraites : l'Assemblée débat de l'âge de départ",
        "Marseille : la métropole présente son plan de tramway",
    )


# ---------------------------------------------------------------- social


def test_each_platform_gets_a_share_of_the_call_budget() -> None:
    calls: list[str] = []

    def fetch(url: str, headers: dict[str, str]) -> tuple[int, str]:
        calls.append(url)
        return 404, ""

    cfg = {
        "max_calls": 9,
        "terms": ["retraites", "budget", "assemblée", "matignon"],
        "bluesky": {"hosts": ["https://a.test", "https://b.test"]},
        "mastodon": {"instances": ["m1.test", "m2.test"], "tags": ["a", "b", "c", "d"]},
        "reddit": {"subreddits": ["france", "actualite"]},
        "x": {"query": "q"},
    }
    got = collect_social("fr", fetch=fetch, now=NOW, config=cfg, x_token="")
    assert any("reddit.com" in url for url in calls)
    reports = {r.platform: r for r in got.reports}
    assert reports["x"].calls == 0
    assert any("X_BEARER_TOKEN" in n for n in reports["x"].notes)
    assert all(r.calls <= 3 for r in reports.values())
    assert got.posts == []


def test_x_payload_becomes_posts_with_links() -> None:
    payload = {
        "data": [
            {
                "id": "1",
                "text": "Retraites : débat",
                "author_id": "9",
                "public_metrics": {"like_count": 5},
            }
        ],
        "includes": {"users": [{"id": "9", "username": "someone"}]},
    }
    [(post, url)] = posts_from_x(payload, query="q", retrieved_at=NOW)
    assert post.platform == "x" and post.reach == 5
    assert url == "https://x.com/someone/status/1"


def test_reddit_keeps_only_political_posts() -> None:
    atom = (
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<entry><id>a</id><title>Retraites : l'Assemblée débat</title>"
        '<link href="https://www.reddit.com/r/france/a"/></entry>'
        "<entry><id>b</id><title>Meilleure boulangerie de Lyon ?</title>"
        '<link href="https://www.reddit.com/r/france/b"/></entry></feed>'
    )
    rows = posts_from_reddit(atom, subreddit="france", retrieved_at=NOW)
    assert len(rows) == 2
    kept = [p for p, _ in rows if is_political(p.text, ["retraites"])]
    assert [p.text for p in kept] == ["Retraites : l'Assemblée débat"]


def test_posts_link_only_with_enough_shared_words() -> None:
    from newsie.domain import SocialPost

    post = SocialPost(
        platform="x",
        external_id="1",
        author_handle="a",
        text="Débat sur l'âge de départ à la retraite",
        topic="t",
        retrieved_at=NOW,
    )
    other = SocialPost(
        platform="x",
        external_id="2",
        author_handle="a",
        text="Match de football ce soir",
        topic="t",
        retrieved_at=NOW,
    )
    linked = link_posts({"ev": "Retraites : l'âge de départ en débat"}, [post, other])
    assert [p.external_id for p in linked["ev"]] == ["1"]


# ---------------------------------------------------------------- end to end


def test_offline_poc_runs_feeds_to_traced_pages(tmp_path: Path) -> None:
    res = run_poc(_settings(), edition="fr", live=False, now=NOW)
    s = summary(res)

    # Events: the pensions debate passes the gate, the budget vote does not.
    passing = [e for e in res.events if e.passes_gate]
    assert len(passing) == 1
    assert passing[0].origins >= GATE_ORIGINS
    assert passing[0].topic == "retraites"
    assert any("Budget" in e.story.title_hint and not e.passes_gate for e in res.events)
    # Opinion pieces alone never open an event.
    assert all(any(a.tier_at_ingest != SourceTier.OPINION for a in e.articles) for e in res.events)

    # Tracing was fed from live ingest, and live official facts wait for approval.
    [topic] = res.topics
    assert topic.live_documents > 0
    proposed = [r for r in topic.trace.roots if r.source.id.startswith("live-")]
    assert proposed and all(r.status == "proposed" for r in proposed)
    texts = [r.sentence.text for r in topic.trace.roots]
    assert len(texts) == len(set(texts)), "a repeated official fact must not show twice"
    assert topic.trace.forks

    # Social posts: collected, linked to events, never counted as sources.
    assert s["social"]["posts"] > 0
    assert s["social"]["linked_to_events"] > 0
    article_urls = {a.url for e in res.events for a in e.articles}
    assert not any(res.social and res.social.url_for(p) in article_urls for p in res.social.posts)  # type: ignore[union-attr]

    index = write_site(res, tmp_path)
    html = index.read_text(encoding="utf-8")
    assert '"slug": "retraites"' in html and "ne compte jamais comme source" in html
    assert "__DATA__" not in html and "</script>" in html
    assert (tmp_path / "fonts" / "newsreader-latin-opsz-normal.woff2").exists()
    assert (tmp_path / "retraites.html").exists()
    data = json.loads((tmp_path / "poc.json").read_text(encoding="utf-8"))
    assert data["events_passing_gate"] == 1
    page = (tmp_path / "retraites.html").read_text(encoding="utf-8")
    assert "à valider" in page and "__FOOT__" not in page and "__BACK__" not in page
    assert 'class="back"' in page


def test_edition_data_prints_a_fork_with_readings_from_several_positions() -> None:
    from newsie.poc import edition_data

    data = edition_data(run_poc(_settings(), edition="fr", live=False, now=NOW))
    lead = data["events"][0]
    assert lead["gate"] and lead["topic"]["slug"] == "retraites"
    fork = lead["fork"]
    assert fork and len({r["position"] for r in fork["readings"]}) >= 2
    assert [p["id"] for p in data["positions"]] == [
        "left",
        "centre-left",
        "centre",
        "centre-right",
        "right",
    ]
    assert not data["live"]


# ---------------------------------------------------------------- editions


def test_german_registry_covers_the_spectrum_too() -> None:
    sources = load_live_sources(edition="de")
    reporting = {s.spectrum for s in sources if s.tier == SourceTier.REPORTING}
    for position in (
        Spectrum.LEFT,
        Spectrum.CENTRE_LEFT,
        Spectrum.CENTRE,
        Spectrum.CENTRE_RIGHT,
        Spectrum.RIGHT,
    ):
        assert position in reporting, position
    parties = {s.id for s in sources if s.spectrum == Spectrum.PARTY}
    assert {"cdu", "csu", "spd", "gruene", "fdp", "linke", "afd", "bsw"} <= parties
    assert {"mieterbund", "hausundgrund"} <= {s.id for s in sources}
    assert all(s.language == "de" and s.spectrum_basis for s in sources)


def test_german_text_rules() -> None:
    from newsie.tracing.text import content_words, quantities, sentences, shared_figures

    assert sentences("Der Bundestag hat am 17. Dezember beschlossen. Das gilt ab 2027.") == [
        "Der Bundestag hat am 17. Dezember beschlossen.",
        "Das gilt ab 2027.",
    ]
    assert sentences("Le COR prévoit un déficit en 2030. Le débat reprend.") == [
        "Le COR prévoit un déficit en 2030.",
        "Le débat reprend.",
    ]
    assert "und" not in content_words("Mieter und Vermieter", lang="de")
    # Same number, different unit: not the same figure.
    assert not shared_figures(quantities("bis zu 3 Wohnungen"), quantities("über 3 % Erhöhung"))
    assert shared_figures(quantities("über 3 % pro Jahr"), quantities("3 Prozent mehr")) == {"3"}


def test_german_poc_traces_the_rent_law_in_german(tmp_path: Path) -> None:
    from newsie.poc import edition_links

    res = run_poc(_settings(), edition="de", live=False, now=NOW)
    passing = [e for e in res.events if e.passes_gate]
    assert len(passing) == 1 and passing[0].topic == "mietrecht"
    [topic] = res.topics
    assert topic.trace.corpus.language == "de" and topic.trace.forks
    texts = [c.sentence.text for c in topic.trace.claims]
    assert len(texts) == len(set(texts)), "a live claim must not repeat the corpus"
    index = write_site(res, tmp_path / "de", edition_links(["fr", "de"], "de"))
    html = index.read_text(encoding="utf-8")
    assert '<html lang="de">' in html and "Lesen nach" in html
    assert '"href": "../fr/"' in html and '"current": true' in html
    page = (tmp_path / "de" / "mietrecht.html").read_text(encoding="utf-8")
    assert '<html lang="de">' in page and "Gabelung" in page


def test_cli_builds_both_editions_with_a_front_door(tmp_path: Path) -> None:
    from newsie.cli import main

    try:
        main(["poc", "--out", str(tmp_path)])
    except SystemExit as exc:  # main() exits with the command's code
        assert exc.code in (0, None)
    for code in ("fr", "de"):
        assert (tmp_path / code / "index.html").exists()
    root = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "url=fr/" in root and 'href="de/"' in root
