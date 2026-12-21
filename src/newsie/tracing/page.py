"""Render a TopicTrace as one self-contained HTML page (French UI)."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

from newsie.tracing.model import TopicTrace
from newsie.tracing.text import figures


def to_data(t: TopicTrace) -> dict[str, Any]:
    pos_label = {p.id: p.label for p in t.corpus.positions}
    fork_roots = {f.root_id for f in t.forks}
    roots: list[dict[str, Any]] = []
    for r in t.roots:
        links = t.links_for_root(r.id)
        roots.append(
            {
                "id": r.id,
                "text": r.sentence.text,
                "source": r.source.speaker,
                "url": r.source.url,
                "reported_by": len(r.reported_by),
                "origins": r.reported_by,
                "approved_by": r.approved_by,
                "fork": r.id in fork_roots,
                "links": [
                    {
                        "claim": link.claim_id,
                        "kind": link.kind,
                        "figures": [s for s in link.shared if s in figures(r.sentence.text)],
                    }
                    for link in links
                ],
                "omitted_by": [o.position_id for o in t.omissions if o.root_id == r.id],
            }
        )
    roots.sort(key=lambda r: (not r["fork"], -len(r["links"]), -r["reported_by"]))
    unanchored = {c.id for c in t.unanchored_claims()}
    claims = {
        c.id: {
            "text": c.sentence.text,
            "speaker": c.speaker.speaker,
            "basis": c.speaker.basis,
            "url": c.speaker.url,
            "position": c.position_id,
            "unanchored": c.id in unanchored,
        }
        for c in t.claims
    }
    return {
        "title": t.corpus.title,
        "question": t.corpus.question,
        "positions": [{"id": p.id, "label": p.label} for p in t.corpus.positions],
        "pos_label": pos_label,
        "roots": [r for r in roots if r["links"]] + [r for r in roots if not r["links"]],
        "claims": claims,
        "stats": {
            "roots": len(t.roots),
            "claims": len(t.claims),
            "forks": len(t.forks),
            "unanchored": len(unanchored),
        },
    }


DEMO_FOOT = (
    "Version 1 du moteur Newsie, sur un petit corpus de démonstration : résumés en français "
    "de sources publiques, chacun relié à sa source. Les liens en pointillés sont devinés par "
    "le moteur. La validation des faits est simulée dans cette version. Les positions sont un "
    "premier regroupement, par ce qui est défendu et non par qui le défend. Aucun score, aucun "
    "classement."
)


def render(t: TopicTrace, *, foot: str = DEMO_FOOT, back: str = "") -> str:
    """`back`: link to the edition page, shown as a masthead when set."""
    data = to_data(t)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        _TEMPLATE.replace("__TITLE__", escape(f"Newsie : {data['title']}"))
        .replace("__QUESTION__", escape(data["question"]))
        .replace("__FOOT__", escape(foot))
        .replace(
            "__BACK__",
            f'<p class="back"><a href="{escape(back)}">Newsie</a>'
            "<span>Une question, toutes ses positions</span></p>"
            if back
            else "",
        )
        .replace("__DATA__", payload)
    )


_TEMPLATE = (Path(__file__).with_name("topic.html")).read_text(encoding="utf-8")
