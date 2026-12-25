"""The ten French parties tracked in sources_fr.yaml, with topic-position weights.

Weights are editorial judgements grounded in the French topic corpora (and the
speakers already labeled there). They are shown in the match breakdown and never
rank sources in the tracing engine.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Party:
    id: str
    name: str
    short: str


FR_PARTIES: tuple[Party, ...] = (
    Party("lfi", "La France insoumise", "LFI"),
    Party("pcf", "Parti communiste français", "PCF"),
    Party("ps", "Parti socialiste", "PS"),
    Party("ecologistes", "Les Écologistes", "Écologistes"),
    Party("renaissance", "Renaissance", "Renaissance"),
    Party("modem", "MoDem", "MoDem"),
    Party("horizons", "Horizons", "Horizons"),
    Party("lr", "Les Républicains", "LR"),
    Party("rn", "Rassemblement national", "RN"),
    Party("reconquete", "Reconquête", "Reconquête"),
)

PARTY_BY_ID: dict[str, Party] = {p.id: p for p in FR_PARTIES}

# Per-topic: how strongly each party is aligned with each position (0..1).
# Keyed by topic slug, then party id, then position id.
TOPIC_PARTY_WEIGHTS: dict[str, dict[str, dict[str, float]]] = {
    "retraites": {
        # Corpus: Mélenchon / LFI → baisser; left think tanks → financer.
        "lfi": {"baisser": 1.0, "financer": 0.85, "relever": 0.0, "supprimer": 0.15},
        "pcf": {"baisser": 1.0, "financer": 0.9, "relever": 0.0, "supprimer": 0.05},
        "ps": {"baisser": 0.75, "financer": 0.65, "relever": 0.15, "supprimer": 0.35},
        "ecologistes": {"baisser": 0.65, "financer": 0.7, "relever": 0.1, "supprimer": 0.4},
        # Corpus: Attal → supprimer; centre bloc keeps or softens the 2023 reform.
        "renaissance": {"baisser": 0.05, "financer": 0.25, "relever": 0.55, "supprimer": 0.85},
        "modem": {"baisser": 0.05, "financer": 0.3, "relever": 0.7, "supprimer": 0.55},
        # Corpus: Édouard Philippe (Horizons) → relever to 65.
        "horizons": {"baisser": 0.0, "financer": 0.1, "relever": 1.0, "supprimer": 0.25},
        "lr": {"baisser": 0.0, "financer": 0.1, "relever": 0.9, "supprimer": 0.3},
        # Corpus: Le Pen → baisser; Bardella → supprimer.
        "rn": {"baisser": 0.8, "financer": 0.2, "relever": 0.1, "supprimer": 0.75},
        "reconquete": {"baisser": 0.15, "financer": 0.05, "relever": 0.85, "supprimer": 0.35},
    }
}


def party_weights(topic_slug: str) -> dict[str, dict[str, float]]:
    weights = TOPIC_PARTY_WEIGHTS.get(topic_slug)
    if weights is None:
        raise ValueError(f"no party weights for topic {topic_slug!r}")
    return weights
