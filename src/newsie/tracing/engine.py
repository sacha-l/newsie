"""The tracing pipeline: corpus -> roots -> claims -> links -> forks and omissions.

Every step is a fixed rule over the text, so results can be checked by hand:

- **Roots** are sentences from official sources. Approval is mocked in v1.
- **Reported by** counts the independent origins (official or news) that state the
  same fact: same figure plus a shared word, or three shared words.
- **Claims** are sentences from everyone else. A claim's position is its speaker's
  declared position; when none is declared, the topic's cue phrases decide.
- **Links** join a claim to a root. A shared figure or topic-glossary term scores 2, a
  shared word 1, naming the root's source 1. *Explicit* when the claim repeats a figure from
  the root and also shares a word with it or names its source. *Guess* when the
  overlap is weaker but real. Guesses are always shown as guesses.
- **Fork**: a root that claims from two or more positions rest on.
- **Omission**: a position that says nothing about a root others rest on.
"""

from __future__ import annotations

from newsie.tracing.model import (
    FACT_KINDS,
    REPORT_KINDS,
    Claim,
    Corpus,
    Document,
    Fork,
    Link,
    Omission,
    Root,
    Sentence,
    TopicTrace,
)
from newsie.tracing.text import (
    build_glossary,
    content_words,
    fold,
    quantities,
    sentences,
    shared_figures,
)

GUESS_THRESHOLD = 2

# Names a claim may use for an official source, so "selon le COR" counts as naming it.
SOURCE_ALIASES: dict[str, tuple[str, ...]] = {
    "cor": ("cor", "conseil d'orientation des retraites"),
    "ccomptes": ("cour des comptes",),
}


def _overlap(a: list[str], b: list[str]) -> list[str]:
    bset = set(b)
    return sorted({w for w in a if w in bset})


def _names_source(text: str, source: Document) -> bool:
    folded = f" {fold(text)} "
    for alias in SOURCE_ALIASES.get(source.group, ()):
        if f" {fold(alias)} " in folded or f"le {fold(alias)}" in folded:
            return True
    return False


def _split(doc: Document) -> list[Sentence]:
    return [Sentence(doc.id, i, s) for i, s in enumerate(sentences(doc.text))]


def _position_for(doc: Document, text: str, corpus: Corpus) -> str | None:
    if doc.position:
        return doc.position
    folded = fold(text)
    for pos in corpus.positions:
        if any(fold(cue) in folded for cue in pos.cues):
            return pos.id
    return None


def trace(corpus: Corpus) -> TopicTrace:
    gloss = build_glossary(corpus.glossary)
    lang = corpus.language

    def words(text: str) -> list[str]:
        return content_words(text, gloss, lang)

    by_id = {d.id: d for d in corpus.documents}

    # Roots: official sentences.
    roots: list[Root] = []
    for doc in corpus.documents:
        if doc.kind in FACT_KINDS:
            for s in _split(doc):
                roots.append(Root(id=f"{doc.id}#{s.index}", sentence=s, source=doc))
    # A news document marked as a fact source adds only facts the official sources lack;
    # a sentence restating an official fact counts as reporting it instead.
    official = [(quantities(r.sentence.text), words(r.sentence.text)) for r in roots]
    for doc in corpus.documents:
        if doc.kind in FACT_KINDS or not doc.facts:
            continue
        for s in _split(doc):
            sf, sw = quantities(s.text), words(s.text)
            if any(
                (shared_figures(sf, of) and len(_overlap(sw, ow)) >= 2)
                or len(_overlap(sw, ow)) >= 3
                for of, ow in official
            ):
                continue
            roots.append(Root(id=f"{doc.id}#{s.index}", sentence=s, source=doc))

    # Reported by: independent origins among official and news documents.
    report_sents = [
        (by_id[s.doc_id], s) for d in corpus.documents if d.kind in REPORT_KINDS for s in _split(d)
    ]
    for root in roots:
        rf, rw = quantities(root.sentence.text), words(root.sentence.text)
        origins = {root.source.origin}
        for doc, s in report_sents:
            if doc.origin in origins:
                continue
            shared_f = shared_figures(rf, quantities(s.text))
            shared_w = _overlap(rw, words(s.text))
            if (shared_f and shared_w) or len(shared_w) >= 3:
                origins.add(doc.origin)
        root.reported_by = sorted(origins)

    # Claims: sentences from people arguing a position.
    claims: list[Claim] = []
    for doc in corpus.documents:
        if doc.kind in REPORT_KINDS:
            continue
        for s in _split(doc):
            pos = _position_for(doc, s.text, corpus)
            if pos is None:
                continue
            claims.append(Claim(id=f"{doc.id}#{s.index}", sentence=s, speaker=doc, position_id=pos))

    # Links.
    links: list[Link] = []
    for claim in claims:
        cf, cw = quantities(claim.sentence.text), words(claim.sentence.text)
        for root in roots:
            common_f = sorted(shared_figures(cf, quantities(root.sentence.text)))
            common_w = _overlap(cw, words(root.sentence.text))
            named = _names_source(claim.sentence.text, root.source)
            # A topic-glossary term (e.g. "démographie") weighs as much as a figure.
            word_score = sum(2 if w.startswith("~") else 1 for w in common_w)
            score = 2 * len(common_f) + word_score + (1 if named else 0)
            if common_f and (common_w or named):
                kind = "explicit"
            elif score >= GUESS_THRESHOLD:
                kind = "guess"
            else:
                continue
            shared = tuple(common_f) + tuple(w.lstrip("~") for w in common_w)
            links.append(Link(claim.id, root.id, kind, score, shared))  # type: ignore[arg-type]

    # Keep, for each claim, only its strongest links: explicit ones if it has any,
    # otherwise its best-scoring guesses. A claim rests on a few facts, not on all.
    best: list[Link] = []
    for claim in claims:
        mine = [link for link in links if link.claim_id == claim.id]
        explicit = [link for link in mine if link.kind == "explicit"]
        if explicit:
            best.extend(explicit)
        elif mine:
            top = max(link.score for link in mine)
            best.extend(link for link in mine if link.score == top)
    links = best

    # Forks and omissions.
    claim_pos = {c.id: c.position_id for c in claims}
    all_pos = [p.id for p in corpus.positions]
    forks: list[Fork] = []
    omissions: list[Omission] = []
    for root in roots:
        positions = sorted({claim_pos[link.claim_id] for link in links if link.root_id == root.id})
        if len(positions) >= 2:
            forks.append(Fork(root.id, tuple(positions)))
        if positions:
            omissions.extend(Omission(root.id, p) for p in all_pos if p not in positions)

    return TopicTrace(corpus, roots, claims, links, forks, omissions)
