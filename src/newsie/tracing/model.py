"""Data model for the tracing engine, and the corpus loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml

Kind = Literal["official", "news", "think_tank", "politician", "employer", "economist", "union"]
LinkKind = Literal["explicit", "guess"]

FACT_KINDS: frozenset[str] = frozenset({"official"})
REPORT_KINDS: frozenset[str] = frozenset({"official", "news"})


@dataclass(frozen=True)
class Position:
    id: str
    label: str
    cues: tuple[str, ...] = ()


@dataclass(frozen=True)
class Document:
    id: str
    speaker: str
    kind: str
    url: str
    text: str
    group: str = ""
    basis: str = ""
    position: str | None = None
    date: str = ""
    # A news document may be marked as a fact source, for example a wire report of a law's
    # text while the official text is not online yet. Its sentences can then be facts.
    facts: bool = False

    @property
    def origin(self) -> str:
        """Independent origin: outlets in one group count once."""
        return self.group or self.id


@dataclass(frozen=True)
class Corpus:
    slug: str
    title: str
    question: str
    positions: tuple[Position, ...]
    documents: tuple[Document, ...]
    glossary: tuple[tuple[str, ...], ...] = ()
    keywords: tuple[str, ...] = ()
    language: str = "fr"


@dataclass(frozen=True)
class Sentence:
    doc_id: str
    index: int
    text: str


@dataclass
class Root:
    id: str
    sentence: Sentence
    source: Document
    reported_by: list[str] = field(default_factory=list)  # independent origins
    status: str = "approved"
    approved_by: str = "auto (mock, v1)"


@dataclass
class Claim:
    id: str
    sentence: Sentence
    speaker: Document
    position_id: str


@dataclass(frozen=True)
class Link:
    claim_id: str
    root_id: str
    kind: LinkKind
    score: int
    shared: tuple[str, ...]


@dataclass(frozen=True)
class Fork:
    root_id: str
    position_ids: tuple[str, ...]


@dataclass(frozen=True)
class Omission:
    root_id: str
    position_id: str


@dataclass
class TopicTrace:
    corpus: Corpus
    roots: list[Root]
    claims: list[Claim]
    links: list[Link]
    forks: list[Fork]
    omissions: list[Omission]

    def links_for_root(self, root_id: str) -> list[Link]:
        return [link for link in self.links if link.root_id == root_id]

    def unanchored_claims(self) -> list[Claim]:
        linked = {link.claim_id for link in self.links}
        return [c for c in self.claims if c.id not in linked]


def load_corpus(path: str | Path) -> Corpus:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    topic = raw["topic"]
    positions = tuple(
        Position(id=p["id"], label=p["label"], cues=tuple(p.get("cues", ())))
        for p in raw["positions"]
    )
    known = {p.id for p in positions}
    docs: list[Document] = []
    for d in raw["documents"]:
        pos = d.get("position")
        if pos is not None and pos not in known:
            raise ValueError(f"document {d['id']}: unknown position {pos!r}")
        docs.append(
            Document(
                id=d["id"],
                speaker=d["speaker"],
                kind=d["kind"],
                url=d["url"],
                text=" ".join(str(d["text"]).split()),
                group=d.get("group", ""),
                basis=d.get("basis", ""),
                position=pos,
                date=str(d.get("date", "")),
                facts=bool(d.get("facts", False)),
            )
        )
    glossary = tuple(tuple(g) for g in raw.get("glossary", ()))
    return Corpus(
        slug=topic["slug"],
        title=topic["title"],
        question=topic["question"],
        positions=positions,
        documents=tuple(docs),
        glossary=glossary,
        keywords=tuple(str(k) for k in topic.get("keywords", ())),
        language=str(topic.get("language", "fr")),
    )
