"""The combined POC: one run from feeds to traced topic pages.

    sources (60 FR outlets, official bodies, think tanks, parties)
      -> ingest, origins, embed, events            (scraping v1 + PR #3 events)
      -> coverage per source and per event         (research: the coverage gate)
      -> social posts linked to events             (cursor-rework social feeds; attention only)
      -> live articles routed to topics -> trace   (engine/retraites-v1 tracing engine)
      -> one edition page + one page per topic

Rules kept from every branch: social posts are never evidence; origins, not articles,
are counted; engine-proposed facts from live official sources stay "proposed" until a
person approves them; nothing here publishes anything.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

from newsie.adapters.fixture import FixtureAdapter
from newsie.adapters.registry import AdapterRouter
from newsie.config import Settings
from newsie.domain import Article, Source, SourceTier, Spectrum, Story
from newsie.embeddings import EmbeddingProvider, LexicalEmbeddingProvider, OpenAIEmbeddingProvider
from newsie.i18n import DAYS, EDITIONS, MONTHS, POSITIONS, SERVER, TIERS, edition_ui
from newsie.pipeline import DigestPipeline, PipelineResult
from newsie.social_feeds import SocialCollection, collect_social, fixture_fetch, link_posts
from newsie.sources import load_seed_sources
from newsie.store_factory import create_store
from newsie.tracing import load_corpus, trace
from newsie.tracing.model import Corpus, Document, TopicTrace
from newsie.tracing.page import render as render_topic
from newsie.tracing.page import to_data
from newsie.tracing.text import fold, sentences

ROOT = Path(__file__).resolve().parents[2]
TOPICS_DIR = ROOT / "data" / "topics"

# Coverage gate from the tracing plan: enough independent origins across enough of the
# spectrum before an event is worth the expensive full-text tracing.
GATE_ORIGINS = 6
GATE_POSITIONS = 3
SPECTRUM_POSITIONS = (
    Spectrum.LEFT,
    Spectrum.CENTRE_LEFT,
    Spectrum.CENTRE,
    Spectrum.CENTRE_RIGHT,
    Spectrum.RIGHT,
)
LEXICAL_THRESHOLD = 0.4
LIVE_DOC_CHARS = 1500
LIVE_DOC_SENTENCES = 8


@dataclass
class SourceHealth:
    source: Source
    items: int = 0
    full_text: int = 0
    partial: int = 0
    error: str = ""

    @property
    def status(self) -> str:
        if self.error:
            return "error"
        return "ok" if self.items else "empty"


@dataclass
class EventCoverage:
    story: Story
    articles: list[Article]
    origins: int
    positions: list[str]
    full_text_origins: int
    passes_gate: bool
    gate_note: str
    topic: str = ""
    social: list[Any] = field(default_factory=list)


@dataclass
class TopicResult:
    slug: str
    title: str
    question: str
    trace: TopicTrace
    live_documents: int
    proposed_roots: int
    social: list[Any] = field(default_factory=list)


@dataclass
class PocResult:
    edition: str
    mode: str
    ran_at: datetime
    pipeline: PipelineResult
    sources: list[SourceHealth]
    events: list[EventCoverage]
    topics: list[TopicResult]
    social: SocialCollection | None
    unlinked_social: list[Any]


def pick_embedder(settings: Settings) -> tuple[EmbeddingProvider, float]:
    """OpenAI when a key is set; otherwise shared-word embeddings with their own threshold."""
    if settings.openai_api_key:
        return (
            OpenAIEmbeddingProvider(
                settings.openai_api_key, settings.embedding_model, settings.embedding_dim
            ),
            settings.cluster_similarity_threshold,
        )
    return LexicalEmbeddingProvider(settings.embedding_dim), LEXICAL_THRESHOLD


# ---------------------------------------------------------------- coverage


def source_health(
    sources: list[Source], articles: list[Article], fetch_errors: list[str]
) -> list[SourceHealth]:
    rows = {s.id: SourceHealth(s) for s in sources}
    for art in articles:
        row = rows.get(art.source_id)
        if row is None:
            continue
        row.items += 1
        if art.full_text and not art.partial:
            row.full_text += 1
        if art.partial:
            row.partial += 1
    for note in fetch_errors:
        sid, _, msg = note.partition(":")
        if sid in rows and not rows[sid].items:
            rows[sid].error = msg.strip()[:160]
    return list(rows.values())


def event_coverage(
    stories: list[Story], articles: list[Article], sources: dict[str, Source]
) -> list[EventCoverage]:
    by_id = {a.id: a for a in articles}
    out: list[EventCoverage] = []
    for story in stories:
        members = [by_id[i] for i in story.article_ids if i in by_id]
        if not any(
            a.tier_at_ingest in (SourceTier.REPORTING, SourceTier.OFFICIAL) for a in members
        ):
            continue  # an opinion piece alone is not an event; topics pick it up
        counted = [a for a in members if a.tier_at_ingest != SourceTier.SOCIAL_SIGNAL]
        origins = {a.origin_id or f"source:{a.source_id}" for a in counted}
        full = {
            a.origin_id or f"source:{a.source_id}" for a in counted if a.full_text and not a.partial
        }
        spectra = {
            sources[a.source_id].spectrum
            for a in counted
            if a.source_id in sources and sources[a.source_id].spectrum in SPECTRUM_POSITIONS
        }
        positions = [s.value for s in SPECTRUM_POSITIONS if s in spectra]
        passes = len(origins) >= GATE_ORIGINS and len(positions) >= GATE_POSITIONS
        if passes:
            note = f"{len(origins)} origines indépendantes, {len(positions)} positions : traçable"
            if len(full) < GATE_ORIGINS:
                note += f" (texte intégral pour {len(full)} origine(s) seulement)"
        else:
            missing = []
            if len(origins) < GATE_ORIGINS:
                missing.append(f"{len(origins)}/{GATE_ORIGINS} origines")
            if len(positions) < GATE_POSITIONS:
                missing.append(f"{len(positions)}/{GATE_POSITIONS} positions")
            note = "Sous le seuil : " + ", ".join(missing) + ". Titres seulement."
        out.append(EventCoverage(story, members, len(origins), positions, len(full), passes, note))
    out.sort(key=lambda e: (not e.passes_gate, -e.origins, -len(e.articles)))
    return out


# ---------------------------------------------------------------- topics


def matches_topic(article: Article, corpus: Corpus) -> bool:
    if not corpus.keywords:
        return False
    title = f" {fold(article.title)} "
    body = f" {fold(article.body_text())} "
    keys = [fold(k) for k in corpus.keywords]
    if any(k in title for k in keys):
        return True
    return sum(1 for k in keys if k in body) >= 2


def _kind_for(source: Source) -> str:
    if source.tier == SourceTier.OFFICIAL:
        return "official"
    if source.tier == SourceTier.REPORTING:
        return "news"
    if source.spectrum == Spectrum.PARTY:
        return "politician"
    return "think_tank"


def live_document(article: Article, source: Source) -> Document:
    text = " ".join(article.body_text().split())[:LIVE_DOC_CHARS]
    text = " ".join(sentences(text)[:LIVE_DOC_SENTENCES])
    digest = hashlib.sha256(article.canonical_url.encode("utf-8")).hexdigest()[:10]
    when = article.published_at or article.retrieved_at
    return Document(
        id=f"live-{source.id}-{digest}",
        speaker=source.name,
        kind=_kind_for(source),
        url=article.url,
        text=text,
        group=source.publisher_group or source.id,
        basis=source.spectrum_basis,
        position=None,
        date=when.date().isoformat(),
    )


def _same_fact(a: str, b: str, lang: str = "fr") -> bool:
    from newsie.tracing.text import content_words, quantities, shared_figures

    wa, wb = set(content_words(a, lang=lang)), set(content_words(b, lang=lang))
    if wa and wb and len(wa & wb) / len(wa | wb) >= 0.8:
        return True  # the same sentence, give or take a word
    return bool(shared_figures(quantities(a), quantities(b))) and len(wa & wb) >= 2


def _same_sentence(a: str, b: str, lang: str) -> bool:
    from newsie.tracing.text import content_words

    wa, wb = set(content_words(a, lang=lang)), set(content_words(b, lang=lang))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.6


def _split_repeats(corpus: Corpus, live: list[Document]) -> list[Document]:
    """Live documents must not repeat what the topic already holds.

    - A live official sentence that restates a known fact is kept as reporting of it
      (kind "news"), so it adds to "reported by" instead of showing the fact twice.
    - A live sentence from a speaker already in the corpus that says what that speaker's
      corpus document already says is dropped, so a claim never shows twice.
    """
    lang = corpus.language
    known = [s for d in corpus.documents if d.kind == "official" for s in sentences(d.text)]
    said: dict[str, list[str]] = {}
    for d in corpus.documents:
        said.setdefault(d.origin, []).extend(sentences(d.text))
    out: list[Document] = []
    for doc in live:
        own = said.get(doc.origin, [])
        kept = [s for s in sentences(doc.text) if not any(_same_sentence(s, o, lang) for o in own)]
        if not kept:
            continue
        doc = replace(doc, text=" ".join(kept))
        if doc.kind != "official":
            out.append(doc)
            continue
        fresh: list[str] = []
        repeats: list[str] = []
        for sent in kept:
            (repeats if any(_same_fact(sent, k, lang) for k in known) else fresh).append(sent)
        if fresh:
            out.append(replace(doc, text=" ".join(fresh)))
        if repeats:
            out.append(replace(doc, id=f"{doc.id}-r", kind="news", text=" ".join(repeats)))
    return out


def trace_topics(
    articles: list[Article],
    sources: dict[str, Source],
    topics_dir: Path = TOPICS_DIR / "fr",
    *,
    edition: str = "fr",
) -> list[TopicResult]:
    results: list[TopicResult] = []
    for path in sorted(topics_dir.glob("*.yaml")):
        corpus = load_corpus(path)
        live: list[Document] = []
        seen: set[str] = set()
        for art in articles:
            src = sources.get(art.source_id)
            if src is None or src.tier == SourceTier.SOCIAL_SIGNAL:
                continue
            if not matches_topic(art, corpus):
                continue
            doc = live_document(art, src)
            if doc.id in seen or not doc.text:
                continue
            seen.add(doc.id)
            live.append(doc)
        live = _split_repeats(corpus, live)
        traced = trace(replace(corpus, documents=corpus.documents + tuple(live)))
        proposed = 0
        for root in traced.roots:
            if root.source.id.startswith("live-"):
                root.status = "proposed"
                root.approved_by = SERVER.get(edition, SERVER["fr"])["to_approve"]
                proposed += 1
        results.append(
            TopicResult(corpus.slug, corpus.title, corpus.question, traced, len(live), proposed)
        )
    return results


# ---------------------------------------------------------------- run


def run_poc(
    settings: Settings,
    *,
    edition: str = "fr",
    live: bool = False,
    social: bool = True,
    topics_dir: Path | None = None,
    now: datetime | None = None,
    max_fetches: int = 400,
) -> PocResult:
    moment = now or datetime.now(UTC)
    embedder, threshold = pick_embedder(settings)
    settings = settings.model_copy(
        update={
            "demo_mode": not live,
            "max_sources_per_run": max(settings.max_sources_per_run, 80),
            "max_fetches_per_run": max_fetches,
            "max_pipeline_steps": max(settings.max_pipeline_steps, 64),
            "cluster_similarity_threshold": threshold,
        }
    )
    # The POC rebuilds its edition each run, so it keeps nothing between runs.
    store = create_store(settings, force_memory=True)
    sources = load_seed_sources(demo_mode=not live, edition=edition)
    for src in sources:
        store.upsert_source(src)
    adapter = AdapterRouter(allow_fixture_fallback=False) if live else FixtureAdapter(edition)
    pipeline = DigestPipeline(store, settings, adapter=adapter, embedder=embedder)
    result = pipeline.run()
    articles = store.list_articles()
    smap = store.sources
    health = source_health(sources, articles, result.fetch_errors)
    events = event_coverage(store.list_stories(), articles, smap)
    topics = trace_topics(articles, smap, topics_dir or TOPICS_DIR / edition, edition=edition)

    # Which traced topic does each gated event belong to?
    for ev in events:
        for topic in topics:
            corpus = topic.trace.corpus
            if sum(matches_topic(a, corpus) for a in ev.articles) * 2 >= len(ev.articles):
                ev.topic = topic.slug
                break

    collection: SocialCollection | None = None
    unlinked: list[Any] = []
    if social:
        fetch = None if live else fixture_fetch(edition)
        collection = collect_social(edition, fetch=fetch, now=moment)
        texts = {
            str(ev.story.id): " ".join([ev.story.title_hint] + [a.title for a in ev.articles])
            for ev in events
        }
        linked = link_posts(texts, collection.posts)
        attached: set[str] = set()
        for ev in events:
            ev.social = linked.get(str(ev.story.id), [])
            attached.update(p.external_id for p in ev.social)
        for topic in topics:
            topic.social = [p for ev in events if ev.topic == topic.slug for p in ev.social]
        unlinked = [p for p in collection.posts if p.external_id not in attached]
    return PocResult(
        edition=edition,
        mode="live" if live else "offline",
        ran_at=moment,
        pipeline=result,
        sources=health,
        events=events,
        topics=topics,
        social=collection,
        unlinked_social=unlinked,
    )


# ---------------------------------------------------------------- output


def summary(res: PocResult) -> dict[str, Any]:
    ok = [h for h in res.sources if h.status == "ok"]
    origins = {a.origin_id or a.source_id for ev in res.events for a in ev.articles}
    return {
        "edition": res.edition,
        "mode": res.mode,
        "ran_at": res.ran_at.isoformat(),
        "sources": {
            "configured": len(res.sources),
            "answered": len(ok),
            "by_tier": dict(Counter(h.source.tier.value for h in ok)),
            "by_spectrum": dict(Counter(h.source.spectrum.value for h in ok)),
            "failing": [h.source.id for h in res.sources if h.status != "ok"],
        },
        "articles": sum(h.items for h in res.sources),
        "independent_origins": len(origins),
        "events": len(res.events),
        "events_passing_gate": sum(e.passes_gate for e in res.events),
        "topics": {
            t.slug: {
                **to_data(t.trace)["stats"],
                "live_documents": t.live_documents,
                "proposed_roots": t.proposed_roots,
                "social_posts": len(t.social),
            }
            for t in res.topics
        },
        "social": {
            "posts": len(res.social.posts) if res.social else 0,
            "by_platform": {r.platform: r.posts for r in res.social.reports} if res.social else {},
            "notes": {r.platform: r.notes for r in res.social.reports if r.notes}
            if res.social
            else {},
            "linked_to_events": sum(len(e.social) for e in res.events),
        },
        "pipeline": {
            "status": res.pipeline.run.status,
            "errors": res.pipeline.errors,
        },
    }


FONTS_DIR = Path(__file__).with_name("fonts")


def write_site(res: PocResult, out: Path, editions: list[dict[str, Any]] | None = None) -> Path:
    """Write one edition into `out`. `editions` lists every edition built beside it."""
    out.mkdir(parents=True, exist_ok=True)
    fonts = out / "fonts"
    fonts.mkdir(exist_ok=True)
    for font in FONTS_DIR.iterdir():
        (fonts / font.name).write_bytes(font.read_bytes())
    for topic in res.topics:
        if topic.live_documents:
            foot = SERVER.get(res.edition, SERVER["fr"])["live_foot"]
            page = render_topic(topic.trace, foot=foot, back="./")
        else:
            page = render_topic(topic.trace, back="./")
        (out / f"{topic.slug}.html").write_text(page, encoding="utf-8")
        (out / f"{topic.slug}.json").write_text(
            json.dumps(to_data(topic.trace), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (out / "poc.json").write_text(
        json.dumps(summary(res), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    index = out / "index.html"
    index.write_text(render_edition(res, editions), encoding="utf-8")
    return index


def edition_links(codes: list[str], current: str) -> list[dict[str, Any]]:
    """Links between editions built side by side as out/<code>/."""
    return [
        {
            "code": c,
            "label": EDITIONS[c]["label"],
            "lang": EDITIONS[c]["lang"],
            "href": f"../{c}/",
            "current": c == current,
        }
        for c in codes
    ]


def write_root(out: Path, codes: list[str]) -> Path:
    """A front door that sends readers to the first edition, with links to all of them."""
    first = codes[0]
    links = "".join(
        f'<li><a href="{c}/" hreflang="{EDITIONS[c]["lang"]}" lang="{EDITIONS[c]["lang"]}">'
        f"{escape(EDITIONS[c]['label'])}</a></li>"
        for c in codes
    )
    page = (
        '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url={first}/">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Newsie</title></head><body style="font-family:Georgia,serif;padding:24px">'
        f"<h1>Newsie</h1><ul>{links}</ul></body></html>"
    )
    path = out / "index.html"
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return path


def _safe_url(value: str) -> str:
    return value if value.startswith(("https://", "http://")) else ""


def _post(post: Any, res: PocResult) -> dict[str, str]:
    url = res.social.url_for(post) if res.social else ""
    return {
        "platform": post.platform,
        "text": post.text,
        "handle": post.author_handle or "",
        "url": _safe_url(url),
    }


def _fork_for(topic: TopicResult | None) -> dict[str, Any] | None:
    """The fork to print with a story: the shared fact most positions read differently."""
    if topic is None:
        return None
    data = to_data(topic.trace)
    forks = [r for r in data["roots"] if r["fork"]]
    if not forks:
        return None
    root = max(
        forks,
        key=lambda r: (
            len({data["claims"][x["claim"]]["position"] for x in r["links"]}),
            r["reported_by"],
        ),
    )
    readings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for kind in ("explicit", "guess"):
        for link in root["links"]:
            claim = data["claims"][link["claim"]]
            if link["kind"] != kind or claim["position"] in seen:
                continue
            seen.add(claim["position"])
            readings.append(
                {
                    "position": data["pos_label"][claim["position"]],
                    "claim": claim["text"],
                    "speaker": claim["speaker"],
                    "url": _safe_url(claim["url"]),
                    "guess": kind == "guess",
                }
            )
    return {
        "fact": root["text"],
        "source": root["source"],
        "url": _safe_url(root["url"]),
        "reported_by": root["reported_by"],
        "readings": readings[:3],
        "topic": topic.slug,
    }


def _date_label(when: datetime, edition: str) -> str:
    from zoneinfo import ZoneInfo

    meta = EDITIONS.get(edition, EDITIONS["fr"])
    local = when.astimezone(ZoneInfo(meta["tz"]))
    lang = meta["lang"]
    day = DAYS[lang].split()[local.weekday()]
    month = MONTHS[lang].split()[local.month - 1]
    if lang == "de":
        return f"{day}, {local.day}. {month} {local.year}, {local:%H:%M} Uhr"
    return f"{day.capitalize()} {local.day} {month} {local.year}, {local:%H:%M}"


def edition_data(res: PocResult, editions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    s = summary(res)
    lang = EDITIONS.get(res.edition, EDITIONS["fr"])["lang"]
    pos_names, tier_names = POSITIONS[lang], TIERS[lang]
    date_label = _date_label(res.ran_at, res.edition)
    names = {h.source.id: h.source for h in res.sources}
    topics = {t.slug: t for t in res.topics}
    events = []
    for ev in res.events:
        topic = topics.get(ev.topic) if ev.passes_gate else None
        events.append(
            {
                "id": str(ev.story.id),
                "title": ev.story.title_hint,
                "origins": ev.origins,
                "positions": ev.positions,
                "gate": ev.passes_gate,
                "gate_note": ev.gate_note,
                "topic": {"slug": topic.slug, "question": topic.question} if topic else None,
                "fork": _fork_for(topic),
                "articles": [
                    {
                        "title": a.title,
                        "url": _safe_url(a.url),
                        "source": names[a.source_id].name if a.source_id in names else a.source_id,
                        "spectrum": names[a.source_id].spectrum.value
                        if a.source_id in names
                        else "",
                        "tier": a.tier_at_ingest.value,
                    }
                    for a in ev.articles
                ],
                "social": [_post(p, res) for p in ev.social],
            }
        )
    return {
        "edition": res.edition,
        "region": EDITIONS.get(res.edition, EDITIONS["fr"])["region"],
        "editions": editions or edition_links([res.edition], res.edition),
        "live": res.mode == "live",
        "date": date_label,
        "stats": {
            "answered": s["sources"]["answered"],
            "configured": s["sources"]["configured"],
            "articles": s["articles"],
            "origins": s["independent_origins"],
            "events": s["events"],
            "gated": s["events_passing_gate"],
            "posts": s["social"]["posts"],
        },
        "gate": {"origins": GATE_ORIGINS, "positions": GATE_POSITIONS},
        "positions": [{"id": p.value, "label": pos_names[p.value]} for p in SPECTRUM_POSITIONS],
        "events": events,
        "topics": [
            {
                "slug": t.slug,
                "question": t.question,
                **to_data(t.trace)["stats"],
                "live": t.live_documents,
                "to_approve": t.proposed_roots,
                "posts": len(t.social),
            }
            for t in res.topics
        ],
        "sources": [
            {
                "name": h.source.name,
                "url": _safe_url(h.source.homepage_url),
                "tier": tier_names.get(h.source.tier.value, h.source.tier.value),
                "spectrum": pos_names.get(h.source.spectrum.value, h.source.spectrum.value),
                "basis": h.source.spectrum_basis,
                "items": h.items,
                "full": h.full_text,
                "partial": h.partial,
                "status": h.status,
                "error": h.error,
            }
            for h in res.sources
        ],
        "platforms": [
            {"platform": r.platform, "posts": r.posts, "calls": r.calls, "notes": r.notes[:3]}
            for r in (res.social.reports if res.social else [])
        ],
        "unlinked": [_post(p, res) for p in res.unlinked_social[:30]],
    }


def render_edition(res: PocResult, editions: list[dict[str, Any]] | None = None) -> str:
    ui = edition_ui(res.edition)
    payload = json.dumps(edition_data(res, editions), ensure_ascii=False).replace("</", "<\\/")
    strings = json.dumps(ui, ensure_ascii=False).replace("</", "<\\/")
    page = _EDITION
    for key, value in (
        ("__LANG__", ui["html_lang"]),
        ("__TITLE__", ui["title"]),
        ("__DESC__", ui["description"]),
        ("__MOTTO__", ui["motto"]),
        ("__SWITCH__", ui["switch"]),
        ("__FOLD__", ui["fold"]),
        ("__F_UNE__", ui["folds"]["une"]),
        ("__F_SPECTRE__", ui["folds"]["spectre"]),
        ("__F_SOURCES__", ui["folds"]["sources"]),
        ("__F_RESEAUX__", ui["folds"]["reseaux"]),
    ):
        page = page.replace(key, escape(value))
    return page.replace("__L__", strings).replace("__DATA__", payload)


_EDITION = (Path(__file__).with_name("edition.html")).read_text(encoding="utf-8")
