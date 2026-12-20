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

LIVE_FOOT = (
    "Page produite par le moteur Newsie à partir du corpus du sujet et des articles collectés "
    "lors de la dernière exécution. Les faits issus de sources officielles collectées en direct "
    "sont proposés par le moteur et restent « à valider » tant qu'une personne ne les a pas "
    "approuvés. Les liens en pointillés sont devinés. Les positions sont regroupées par ce qui "
    "est défendu, non par qui le défend. Aucun score, aucun classement."
)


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


def _same_fact(a: str, b: str) -> bool:
    from newsie.tracing.text import content_words, figures

    shared_f = figures(a) & figures(b)
    wa, wb = set(content_words(a)), set(content_words(b))
    if wa and wb and len(wa & wb) / len(wa | wb) >= 0.8:
        return True  # the same sentence, give or take a word
    return bool(shared_f) and len(wa & wb) >= 2


def _split_repeats(corpus: Corpus, live: list[Document]) -> list[Document]:
    """A live official sentence that restates a fact the topic already has is not a new fact.

    It is kept as reporting of that fact (kind "news"), so it adds to "reported by"
    instead of showing the same fact twice.
    """
    known = [s for d in corpus.documents if d.kind == "official" for s in sentences(d.text)]
    out: list[Document] = []
    for doc in live:
        if doc.kind != "official":
            out.append(doc)
            continue
        fresh: list[str] = []
        repeats: list[str] = []
        for sent in sentences(doc.text):
            (repeats if any(_same_fact(sent, k) for k in known) else fresh).append(sent)
        if fresh:
            out.append(replace(doc, text=" ".join(fresh)))
        if repeats:
            out.append(replace(doc, id=f"{doc.id}-r", kind="news", text=" ".join(repeats)))
    return out


def trace_topics(
    articles: list[Article], sources: dict[str, Source], topics_dir: Path = TOPICS_DIR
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
                root.approved_by = "à valider (proposé par le moteur)"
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
    topics_dir: Path = TOPICS_DIR,
    now: datetime | None = None,
) -> PocResult:
    moment = now or datetime.now(UTC)
    embedder, threshold = pick_embedder(settings)
    settings = settings.model_copy(
        update={
            "demo_mode": not live,
            "max_sources_per_run": max(settings.max_sources_per_run, 80),
            "max_fetches_per_run": max(settings.max_fetches_per_run, 400),
            "max_pipeline_steps": max(settings.max_pipeline_steps, 64),
            "cluster_similarity_threshold": threshold,
        }
    )
    store = create_store(settings, force_memory=not live)
    sources = load_seed_sources(demo_mode=not live, edition=edition)
    for src in sources:
        store.upsert_source(src)
    adapter = AdapterRouter(allow_fixture_fallback=False) if live else FixtureAdapter()
    pipeline = DigestPipeline(store, settings, adapter=adapter, embedder=embedder)
    result = pipeline.run()
    articles = store.list_articles()
    smap = store.sources
    health = source_health(sources, articles, result.fetch_errors)
    events = event_coverage(store.list_stories(), articles, smap)
    topics = trace_topics(articles, smap, topics_dir)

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


def write_site(res: PocResult, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    for topic in res.topics:
        foot = LIVE_FOOT if topic.live_documents else None
        page = render_topic(topic.trace, foot=foot) if foot else render_topic(topic.trace)
        (out / f"{topic.slug}.html").write_text(page, encoding="utf-8")
        (out / f"{topic.slug}.json").write_text(
            json.dumps(to_data(topic.trace), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (out / "poc.json").write_text(
        json.dumps(summary(res), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    index = out / "index.html"
    index.write_text(render_edition(res), encoding="utf-8")
    return index


_POS_FR = {
    "left": "gauche",
    "centre-left": "centre gauche",
    "centre": "centre",
    "centre-right": "centre droit",
    "right": "droite",
    "regional": "régional",
    "official": "officiel",
    "party": "parti",
}
_TIER_FR = {"reporting": "rédaction", "official": "officiel", "opinion": "opinion"}


def _url(value: str) -> str:
    return escape(value) if value.startswith(("https://", "http://")) else ""


def _post_html(post: Any, res: PocResult) -> str:
    url = res.social.url_for(post) if res.social else ""
    link = f' · <a href="{_url(url)}" rel="nofollow">voir</a>' if _url(url) else ""
    return (
        f'<li class="post"><span class="plat">{escape(post.platform)}</span> '
        f"{escape(post.text)}<small>@{escape(post.author_handle or 'inconnu')}{link}</small></li>"
    )


def render_edition(res: PocResult) -> str:
    s = summary(res)
    when = res.ran_at.astimezone().strftime("%d/%m/%Y %H:%M")
    mode = (
        "exécution en direct"
        if res.mode == "live"
        else "exécution hors ligne (articles et posts d'exemple, inventés pour les tests)"
    )
    stat = (
        f'<div class="stats"><span><b>{s["sources"]["answered"]}/{s["sources"]["configured"]}'
        f"</b>sources ont répondu</span><span><b>{s['articles']}</b>articles</span>"
        f"<span><b>{s['independent_origins']}</b>origines indépendantes</span>"
        f"<span><b>{s['events']}</b>événements</span>"
        f"<span><b>{s['events_passing_gate']}</b>au-dessus du seuil</span>"
        f"<span><b>{s['social']['posts']}</b>posts sociaux</span></div>"
    )
    spect = Counter(h.source.spectrum.value for h in res.sources if h.status == "ok")
    spect_html = " ".join(
        f'<span class="chip">{escape(_POS_FR.get(k, k))} · {v}</span>'
        for k, v in sorted(spect.items())
    )
    topic_by_slug = {t.slug: t for t in res.topics}

    ev_html = []
    for ev in res.events:
        heads = "".join(
            f'<li><a href="{_url(a.url)}">{escape(a.title)}</a>'
            f"<small>{escape(res_source_name(res, a.source_id))}</small></li>"
            for a in ev.articles[:12]
        )
        topic = topic_by_slug.get(ev.topic)
        tlink = (
            f'<a class="go" href="{escape(ev.topic)}.html">'
            f"Voir le traçage : {escape(topic.title)} →</a>"
            if topic and ev.passes_gate
            else (
                '<span class="mute">Au-dessus du seuil, mais aucun sujet configuré ne correspond '
                "encore.</span>"
                if ev.passes_gate
                else ""
            )
        )
        posts = "".join(_post_html(p, res) for p in ev.social[:5])
        social = (
            f"<details><summary>{len(ev.social)} post(s) sur les réseaux à ce sujet "
            f"(attention, pas une preuve)</summary><ul>{posts}</ul></details>"
            if ev.social
            else ""
        )
        chips = " ".join(f'<span class="chip">{escape(_POS_FR[p])}</span>' for p in ev.positions)
        ev_html.append(
            f'<article class="ev{" pass" if ev.passes_gate else ""}">'
            f"<h3>{escape(ev.story.title_hint)}</h3>"
            f'<div class="m"><span>{len(ev.articles)} articles</span>'
            f"<span>{ev.origins} origines indépendantes</span>{chips}</div>"
            f'<p class="gate">{escape(ev.gate_note)}</p>{tlink}'
            f"<ul class=heads>{heads}</ul>{social}</article>"
        )

    tp_html = []
    for t in res.topics:
        st = to_data(t.trace)["stats"]
        tp_html.append(
            f'<a class="topic" href="{escape(t.slug)}.html"><b>{escape(t.question)}</b>'
            f"<span>{st['roots']} faits · {st['claims']} affirmations · {st['forks']} "
            f"bifurcations · {t.live_documents} documents collectés en direct · "
            f"{t.proposed_roots} faits à valider · {len(t.social)} posts liés</span></a>"
        )

    rows = []
    for h in sorted(res.sources, key=lambda h: (h.source.tier.value, h.source.spectrum.value)):
        badge = {"ok": "ok", "empty": "vide", "error": "erreur"}[h.status]
        rows.append(
            f'<tr class="{h.status}"><td><a href="{_url(h.source.homepage_url)}">'
            f"{escape(h.source.name)}</a></td><td>{escape(_TIER_FR.get(h.source.tier.value, ''))}"
            f"</td><td>{escape(_POS_FR.get(h.source.spectrum.value, ''))}</td>"
            f"<td>{h.items}</td><td>{h.full_text}</td><td>{h.partial}</td>"
            f'<td><span class="st">{badge}</span> {escape(h.error)}</td></tr>'
        )

    plat = []
    if res.social:
        for r in res.social.reports:
            notes = "; ".join(r.notes[:3])
            plat.append(
                f"<li><b>{escape(r.platform)}</b> : {r.posts} posts, {r.calls} appels"
                + (f' <span class="mute">({escape(notes)})</span>' if notes else "")
                + "</li>"
            )
    unl = "".join(_post_html(p, res) for p in res.unlinked_social[:10])

    return _EDITION.format(
        when=escape(when),
        mode=escape(mode),
        edition=escape(res.edition.upper()),
        stats=stat,
        spectrum=spect_html,
        topics="".join(tp_html) or '<p class="mute">Aucun sujet configuré.</p>',
        events="".join(ev_html) or '<p class="mute">Aucun événement.</p>',
        platforms="".join(plat) or "<li>Réseaux non lus pour cette exécution.</li>",
        unlinked=unl or "<li class=mute>Rien.</li>",
        rows="".join(rows),
        gate_o=GATE_ORIGINS,
        gate_p=GATE_POSITIONS,
    )


def res_source_name(res: PocResult, source_id: str) -> str:
    for h in res.sources:
        if h.source.id == source_id:
            return h.source.name
    return source_id


_EDITION = (Path(__file__).with_name("edition.html")).read_text(encoding="utf-8")
