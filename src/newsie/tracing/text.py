"""Text helpers for French and German: sentences, numbers, content words. Plain rules, no models."""

from __future__ import annotations

import re
import unicodedata

_SENT = re.compile(r"(?<=[.!?»“\"])\s+(?=[A-ZÀ-ÖØ-Ý«„\"])")
# German dates write the day as an ordinal: "am 17. Dezember" is one sentence.
_DAY_END = re.compile(r"\b\d{1,2}\.$")
_MONTH_START = re.compile(
    r"^(Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\b"
)
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_WORD = re.compile(r"[a-zà-öø-ÿœæß']+", re.IGNORECASE)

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

# German function words and units, for the same reason.
STOP_DE: frozenset[str] = frozenset(
    """
    aber als also am an auch auf aus bei beim bin bis bisher da damit dann das dass dem den
    denn der des die dies diese diesem diesen dieser dieses doch dort du durch ein eine einem
    einen einer eines er es etwa für gegen hat hatte hätte haben im in ins ist ja je jede
    jedem jeden jeder jedes kann kein keine können künftig mehr mit muss müssen nach nicht
    noch nun nur ob oder ohne sein seine sich sie sind so soll sollen sowie über um und uns
    unter vom von vor war waren was weil wenn werden wer wie wird wir wo zu zum zur zwar
    jahr jahre jahren monat monate prozent euro millionen milliarden rund etwa weniger
    """.split()
)
STOPS: dict[str, frozenset[str]] = {"fr": STOP, "de": STOP_DE}

_ELISION = re.compile(r"^(?:l|d|qu|n|s|j|c|m|t)'", re.IGNORECASE)


def fold(text: str) -> str:
    """Lowercase and strip accents, for matching only (never for display)."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for part in (p.strip() for p in _SENT.split(text.strip())):
        if not part:
            continue
        if out and _DAY_END.search(out[-1]) and _MONTH_START.match(part):
            out[-1] = f"{out[-1]} {part}"
        else:
            out.append(part)
    return out


def figures(text: str) -> set[str]:
    """Numbers that carry meaning: amounts, rates, ages. Four-digit years are left out."""
    out: set[str] = set()
    for raw in _NUM.findall(text):
        norm = raw.replace(",", ".")
        if re.fullmatch(r"(19|20)\d\d", norm):
            continue
        out.add(norm)
    return out


_QTY = re.compile(r"(\d+(?:[.,]\d+)?)\s*(%|[a-zà-öø-ÿœæß]+)?", re.IGNORECASE)
_PERCENT = {"%", "pour", "prozent"}


def quantities(text: str) -> set[tuple[str, str]]:
    """Figures with the word that follows them: ("3", "%") is not ("3", "wohn").

    A figure with no unit after it keeps an empty unit, which matches any unit.
    """
    out: set[tuple[str, str]] = set()
    for raw, unit in _QTY.findall(text):
        norm = raw.replace(",", ".")
        if re.fullmatch(r"(19|20)\d\d", norm):
            continue
        u = fold(unit or "")
        u = "%" if u in _PERCENT else u[:4]
        out.add((norm, u))
    return out


def shared_figures(a: set[tuple[str, str]], b: set[tuple[str, str]]) -> set[str]:
    """Numbers two texts share with the same unit (or where one gives no unit)."""
    return {n1 for n1, u1 in a for n2, u2 in b if n1 == n2 and (u1 == u2 or not u1 or not u2)}


_SUFFIXES: dict[str, tuple[str, ...]] = {
    "fr": ("iques", "ique", "ies", "ie", "es", "s", "e"),
    "de": ("ungen", "ung", "ern", "en", "er", "es", "e", "n", "s"),
}


def _stem(word: str, lang: str = "fr") -> str:
    """Crude stem: enough to match 'démographique' with 'démographie', 'Mieten' with 'Miete'."""
    for suffix in _SUFFIXES.get(lang, _SUFFIXES["fr"]):
        if len(word) > len(suffix) + 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def content_words(text: str, glossary: dict[str, str] | None = None, lang: str = "fr") -> list[str]:
    """Stemmed content words, each mapped to its glossary group when it has one."""
    stop = STOPS.get(lang, STOP)
    words: list[str] = []
    for raw in _WORD.findall(text):
        w = raw.lower()
        if lang == "fr":
            w = _ELISION.sub("", w)
        w = w.strip("'")
        if not w or w in stop:
            continue
        key = fold(w)
        if glossary and key in glossary:
            words.append(glossary[key])
            continue
        if len(w) < 4:
            continue
        words.append(_stem(key, lang))
    return words


def build_glossary(groups: tuple[tuple[str, ...], ...]) -> dict[str, str]:
    """Each group of related terms maps to its first term: a topic-level synonym list."""
    out: dict[str, str] = {}
    for group in groups:
        canon = "~" + fold(group[0])
        for term in group:
            out[fold(term)] = canon
    return out
