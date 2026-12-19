"""French text helpers: sentences, numbers, content words. Plain rules, no models."""

from __future__ import annotations

import re
import unicodedata

_SENT = re.compile(r"(?<=[.!?»])\s+(?=[A-ZÀ-ÖØ-Ý«])")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_WORD = re.compile(r"[a-zà-öø-ÿœæ']+", re.IGNORECASE)

# Function words and units: shared by every sentence about money or time, so they say
# nothing about which fact a claim rests on.
STOP: frozenset[str] = frozenset(
    """
    alors au aux avec ce ces cet cette comme contre dans de des du elle en entre est et
    être il ils la le les leur leurs lui mais même ne ni non nous on ou par pas plus pour
    puis qu que qui sa sans se selon ses si son sont sur ta te tes un une vers vos votre
    été était sera serait seraient avoir aurait autrefois désormais encore ainsi
    ans an mois milliards milliard millions million euros euro pib point points
    taux environ moins près doit doivent faut peut plus
    """.split()
)

_ELISION = re.compile(r"^(?:l|d|qu|n|s|j|c|m|t)'", re.IGNORECASE)


def fold(text: str) -> str:
    """Lowercase and strip accents, for matching only (never for display)."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text.strip()) if s.strip()]


def figures(text: str) -> set[str]:
    """Numbers that carry meaning: amounts, rates, ages. Four-digit years are left out."""
    out: set[str] = set()
    for raw in _NUM.findall(text):
        norm = raw.replace(",", ".")
        if re.fullmatch(r"(19|20)\d\d", norm):
            continue
        out.add(norm)
    return out


def _stem(word: str) -> str:
    """Crude French stem: enough to match 'démographique' with 'démographie'."""
    for suffix in ("iques", "ique", "ies", "ie", "es", "s", "e"):
        if len(word) > len(suffix) + 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def content_words(text: str, glossary: dict[str, str] | None = None) -> list[str]:
    """Stemmed content words, each mapped to its glossary group when it has one."""
    words: list[str] = []
    for raw in _WORD.findall(text):
        w = _ELISION.sub("", raw.lower()).strip("'")
        if not w or w in STOP:
            continue
        key = fold(w)
        if glossary and key in glossary:
            words.append(glossary[key])
            continue
        if len(w) < 4:
            continue
        words.append(_stem(key))
    return words


def build_glossary(groups: tuple[tuple[str, ...], ...]) -> dict[str, str]:
    """Each group of related terms maps to its first term: a topic-level synonym list."""
    out: dict[str, str] = {}
    for group in groups:
        canon = "~" + fold(group[0])
        for term in group:
            out[fold(term)] = canon
    return out
