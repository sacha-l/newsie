"""French offline fixtures for the POC. Invented text, written for tests; not real articles.

Three events, chosen to exercise the coverage gate:
- pensions debate: 7+ independent origins across left, centre and right -> passes the gate
- budget vote: 4 origins -> below the gate, headline digest only
- a regional story: 1 origin -> below the gate
Figures in the pensions articles repeat figures from the official fixture, so the
tracing engine can find explicit links.
"""

from __future__ import annotations

FIXTURE_ARTICLES_FR: dict[str, list[dict[str, str]]] = {
    "viepublique": [
        {
            "url": "https://example.test/viepublique/retraites-cor",
            "title": "Retraites : ce que dit le rapport du Conseil d'orientation des retraites",
            "content": (
                "Le Conseil d'orientation des retraites projette un déficit de 6,8 milliards "
                "d'euros en 2030 pour le système de retraite. "
                "Les dépenses de retraite représentent 14,1 % du PIB en 2025. "
                "La réforme des retraites de 2023 est suspendue jusqu'en janvier 2028. "
                "Un projet de loi sur le financement des retraites doit être examiné au "
                "printemps 2027."
            ),
        },
    ],
    "franceinfo": [
        {
            "url": "https://example.test/franceinfo/retraites-debat-assemblee",
            "title": "Retraites : l'Assemblée débat de l'âge de départ après la suspension",
            "content": (
                "L'Assemblée nationale a ouvert mardi le débat sur l'âge de départ à la retraite. "
                "La réforme de 2023, qui portait l'âge à 64 ans, reste suspendue jusqu'en "
                "janvier 2028. Le COR projette un déficit de 6,8 milliards d'euros en 2030."
            ),
        },
        {
            "url": "https://example.test/franceinfo/budget-2027-vote",
            "title": "Budget 2027 : vote solennel sur la partie recettes à l'Assemblée",
            "content": (
                "Les députés votent mercredi la partie recettes du projet de loi de finances "
                "pour 2027. Le gouvernement vise un déficit public de 4,7 % du PIB."
            ),
        },
    ],
    "lemonde": [
        {
            "url": "https://example.test/lemonde/retraites-age-depart-deputes",
            "title": "Âge de départ à la retraite : les députés rouvrent le débat",
            "content": (
                "Les députés ont rouvert mardi le débat sur l'âge de départ à la retraite, "
                "alors que la réforme de 2023 est suspendue. Le Conseil d'orientation des "
                "retraites prévoit un déficit de 6,8 milliards d'euros en 2030."
            ),
        },
        {
            "url": "https://example.test/lemonde/budget-2027-recettes",
            "title": "Budget 2027 : la partie recettes soumise au vote des députés",
            "content": (
                "La partie recettes du projet de loi de finances pour 2027 est soumise mercredi "
                "au vote des députés. L'objectif de déficit public est fixé à 4,7 % du PIB."
            ),
        },
    ],
    "lefigaro": [
        {
            "url": "https://example.test/lefigaro/retraites-deficit-age",
            "title": "Retraites : à l'Assemblée, le débat sur l'âge de départ reprend",
            "content": (
                "Le débat sur l'âge de départ à la retraite a repris mardi à l'Assemblée. "
                "Avec un déficit projeté de 6,8 milliards d'euros en 2030 selon le COR, "
                "la suspension de la réforme de 2023 pèse sur les comptes."
            ),
        },
        {
            "url": "https://example.test/lefigaro/budget-2027-deficit",
            "title": "Budget 2027 : les députés votent les recettes",
            "content": (
                "Les députés se prononcent mercredi sur les recettes du budget 2027. "
                "Le déficit public visé est de 4,7 % du PIB."
            ),
        },
    ],
    "liberation": [
        {
            "url": "https://example.test/liberation/retraites-assemblee-age",
            "title": "Retraites : l'âge de départ de retour à l'Assemblée",
            "content": (
                "L'âge de départ à la retraite revient mardi en débat à l'Assemblée nationale. "
                "La réforme de 2023 est suspendue jusqu'en janvier 2028, et les syndicats "
                "demandent son abrogation."
            ),
        },
    ],
    "lhumanite": [
        {
            "url": "https://example.test/lhumanite/retraites-abrogation-debat",
            "title": "Retraites : à l'Assemblée, la gauche veut l'abrogation",
            "content": (
                "À l'Assemblée, le débat sur l'âge de départ à la retraite s'est ouvert mardi. "
                "La gauche demande l'abrogation de la réforme de 2023, aujourd'hui suspendue."
            ),
        },
    ],
    "valeursactuelles": [
        {
            "url": "https://example.test/va/retraites-assemblee-deficit",
            "title": "Retraites : le débat sur l'âge de départ s'ouvre à l'Assemblée",
            "content": (
                "Le débat sur l'âge de départ à la retraite s'est ouvert mardi à l'Assemblée. "
                "Le déficit du système atteindrait 6,8 milliards d'euros en 2030."
            ),
        },
    ],
    "lepoint": [
        {
            "url": "https://example.test/lepoint/retraites-age-assemblee",
            "title": "Âge de départ : l'Assemblée relance le débat sur les retraites",
            "content": (
                "L'Assemblée a relancé mardi le débat sur l'âge de départ à la retraite. "
                "La suspension de la réforme de 2023 court jusqu'en janvier 2028."
            ),
        },
        {
            "url": "https://example.test/lepoint/budget-2027-vote-recettes",
            "title": "Budget 2027 : vote sur les recettes mercredi",
            "content": (
                "Le vote sur la partie recettes du budget 2027 a lieu mercredi à l'Assemblée. "
                "Le gouvernement vise 4,7 % de déficit public."
            ),
        },
    ],
    "lobs": [
        {
            "url": "https://example.test/lobs/retraites-age-depart",
            "title": "Retraites : l'âge de départ au cœur du débat à l'Assemblée",
            "content": (
                "L'âge de départ à la retraite est au cœur du débat ouvert mardi à l'Assemblée. "
                "La réforme de 2023 reste suspendue."
            ),
        },
    ],
    "montaigne": [
        {
            "url": "https://example.test/montaigne/retraites-note",
            "title": "Retraites : relever l'âge pour combler le déficit",
            "content": (
                "Avec un déficit de 6,8 milliards d'euros en 2030, il faut relever l'âge de "
                "départ à 65 ans. "
                "La suspension de la réforme de 2023 creuse les comptes sans résoudre le problème."
            ),
        },
    ],
    "laboetie": [
        {
            "url": "https://example.test/laboetie/retraites-note",
            "title": "Retraites : revenir à 60 ans est finançable",
            "content": (
                "Un déficit de 6,8 milliards d'euros en 2030 reste modeste et peut être couvert "
                "par une hausse du taux de cotisation. "
                "Il faut abroger la réforme de 2023 et revenir à 60 ans."
            ),
        },
    ],
    "lfi": [
        {
            "url": "https://example.test/lfi/retraites-communique",
            "title": "Retraites : abrogation maintenant",
            "content": (
                "La suspension ne suffit pas : nous demandons l'abrogation de la réforme et le "
                "retour à 60 ans."
            ),
        },
    ],
    "rn": [
        {
            "url": "https://example.test/rn/retraites-communique",
            "title": "Retraites : revenir à 62 ans",
            "content": (
                "Nous proposons de revenir à 62 ans pour ceux qui ont commencé à travailler tôt. "
                "Les dépenses de retraite, à 14,1 % du PIB, se financent par la croissance."
            ),
        },
    ],
}

# Two more regional/local items so the "below the gate" path has a single-origin event.
FIXTURE_ARTICLES_FR["lefigaro"].append(
    {
        "url": "https://example.test/lefigaro/marseille-transports",
        "title": "Marseille : la métropole présente son plan de tramway",
        "content": (
            "La métropole Aix-Marseille a présenté lundi un plan d'extension du tramway "
            "jusqu'en 2032."
        ),
    }
)

# Social posts for offline runs, shaped like each platform's public API answer.
# Invented handles and text.
SOCIAL_FIXTURES_FR: dict[str, object] = {
    "mastodon:retraites": [
        {
            "id": "m1",
            "content": "<p>Le débat sur l'âge de départ à la retraite reprend à l'Assemblée</p>",
            "url": "https://example.test/@alice/m1",
            "created_at": "2026-12-21T08:00:00Z",
            "account": {"acct": "alice@example.test"},
            "favourites_count": 4,
        },
        {
            "id": "m2",
            "content": "<p>Retraites : abrogation ou 65 ans, l'Assemblée débat</p>",
            "url": "https://example.test/@bob/m2",
            "created_at": "2026-12-21T08:10:00Z",
            "account": {"acct": "bob@example.test"},
            "favourites_count": 1,
        },
    ],
    "bluesky:retraites": {
        "posts": [
            {
                "uri": "at://did:example:carol/app.bsky.feed.post/b1",
                "author": {"handle": "carol.example.test"},
                "record": {
                    "text": "Âge de départ à la retraite : le débat est relancé à l'Assemblée"
                },
                "likeCount": 12,
                "indexedAt": "2026-12-21T09:00:00Z",
            },
            {
                "uri": "at://did:example:dan/app.bsky.feed.post/b2",
                "author": {"handle": "dan.example.test"},
                "record": {"text": "Budget 2027, vote des recettes mercredi à l'Assemblée"},
                "likeCount": 3,
                "indexedAt": "2026-12-21T09:30:00Z",
            },
        ]
    },
    "reddit:france": (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<entry><id>t3_r1</id><title>Retraites : le débat sur l'âge de départ "
        "revient à l'Assemblée</title>"
        '<link href="https://example.test/r/france/r1"/>'
        "<author><name>/u/erin</name></author>"
        "<updated>2026-12-21T10:00:00+00:00</updated></entry>"
        "</feed>"
    ),
}
