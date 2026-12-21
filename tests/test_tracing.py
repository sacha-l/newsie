"""Tracing engine v1: French corpus -> facts, claims, links, forks, omissions."""

from __future__ import annotations

from pathlib import Path

from newsie.tracing import load_corpus, trace
from newsie.tracing.model import Corpus, Document, Position
from newsie.tracing.page import render
from newsie.tracing.text import figures, sentences

CORPUS = Path(__file__).resolve().parents[1] / "data" / "topics" / "fr" / "retraites.yaml"


def _mini(*docs: Document) -> Corpus:
    return Corpus(
        slug="t",
        title="T",
        question="Q ?",
        positions=(Position("a", "A"), Position("b", "B"), Position("c", "C")),
        documents=docs,
        glossary=(("déficit", "déficits"),),
    )


def test_french_sentences_and_figures() -> None:
    text = "Le COR prévoit 2,4 % du PIB en 2070. « Nous financerons tout. » Fin."
    assert sentences(text) == [
        "Le COR prévoit 2,4 % du PIB en 2070.",
        "« Nous financerons tout. »",
        "Fin.",
    ]
    assert figures("2,4 % en 2070 et 62 ans") == {"2.4", "62"}  # years are not figures


def test_shared_figure_makes_an_explicit_link_and_two_positions_make_a_fork() -> None:
    corpus = _mini(
        Document(
            "off",
            "Cour",
            "official",
            "u",
            "Revenir à 62 ans creuserait le déficit de 10,4 milliards.",
            group="c",
        ),
        Document(
            "x",
            "X",
            "politician",
            "u",
            "Revenir à 62 ans est juste et le déficit est faible.",
            position="a",
        ),
        Document(
            "y",
            "Y",
            "think_tank",
            "u",
            "Ce déficit de 10,4 milliards rend le retour à 62 ans impossible.",
            position="b",
        ),
    )
    t = trace(corpus)
    kinds = {(link.claim_id, link.kind) for link in t.links}
    assert ("x#0", "explicit") in kinds and ("y#0", "explicit") in kinds
    assert [f.position_ids for f in t.forks] == [("a", "b")]
    assert [o.position_id for o in t.omissions] == ["c"]


def test_weak_overlap_is_a_guess_and_no_overlap_is_unanchored() -> None:
    corpus = _mini(
        Document(
            "off",
            "COR",
            "official",
            "u",
            "Le déficit du système atteindrait 2,4 % du PIB.",
            group="cor",
        ),
        Document("x", "X", "politician", "u", "Le déficit du système est exagéré.", position="a"),
        Document("y", "Y", "politician", "u", "Nous financerons tout.", position="b"),
    )
    t = trace(corpus)
    assert [(link.claim_id, link.kind) for link in t.links] == [("x#0", "guess")]
    assert [c.id for c in t.unanchored_claims()] == ["y#0"]


def test_reported_by_counts_independent_origins_once() -> None:
    corpus = _mini(
        Document(
            "off",
            "COR",
            "official",
            "u",
            "Le COR prévoit un déficit de 2,4 % du PIB en 2070.",
            group="cor",
        ),
        Document("n1", "A", "news", "u", "Le COR prévoit un déficit de 2,4 % en 2070.", group="g1"),
        Document(
            "n2", "A bis", "news", "u", "Selon le COR, le déficit atteindrait 2,4 %.", group="g1"
        ),
        Document("n3", "B", "news", "u", "Un déficit de 2,4 % est prévu.", group="g2"),
    )
    (root,) = trace(corpus).roots
    assert root.reported_by == ["cor", "g1", "g2"]


def test_pensions_corpus_end_to_end() -> None:
    t = trace(load_corpus(CORPUS))
    assert len(t.roots) == 8
    assert all(r.status == "approved" for r in t.roots)  # approval mocked in v1
    fork_roots = {f.root_id for f in t.forks}
    # Cour des comptes: restoring 62 widens the deficit. Read by both "lower" and "raise".
    assert "ccomptes-2025#0" in fork_roots
    # The COR's 6.8 bn deficit in 2030 is cited by figure.
    assert any(link.root_id == "cor-2026#3" and link.kind == "explicit" for link in t.links)
    html = render(t)
    assert "Bifurcation" in html and "</script>" in html
    assert "<\\/" in html or "</" not in html.split("const D=")[1].split(";\n")[0]
