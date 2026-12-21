"""German offline fixtures for the POC. Invented text, written for tests; not real articles.

Three events, like the French set:
- the rent law vote: 7+ independent origins from left to right -> passes the coverage gate
- the 2027 budget: 3 origins -> below the gate
- a Berlin story: 1 origin -> below the gate
Figures repeat the official fixture, so the tracing engine can find explicit links.
"""

from __future__ import annotations

FIXTURE_ARTICLES_DE: dict[str, list[dict[str, str]]] = {
    "bundesregierung": [
        {
            "url": "https://example.test/bundesregierung/mietrecht",
            "title": "Mietrechtspaket: Was sich für Mieter und Vermieter ändert",
            "content": (
                "In angespannten Wohnungsmärkten zählt der Teil einer jährlichen "
                "Indexmieterhöhung über 3 % nur zur Hälfte. "
                "Die neuen Regeln sollen im Laufe des Jahres 2027 in Kraft treten."
            ),
        }
    ],
    "tagesschau": [
        {
            "url": "https://example.test/tagesschau/mietrecht-bundestag",
            "title": "Bundestag beschließt Mietrechtspaket",
            "content": (
                "Der Bundestag hat das Mietrechtspaket beschlossen. Indexmieten werden in "
                "angespannten Märkten gebremst, der Teil über 3 % zählt nur zur Hälfte."
            ),
        },
        {
            "url": "https://example.test/tagesschau/haushalt-2027",
            "title": "Haushalt 2027: Bundestag berät den Etat",
            "content": "Der Bundestag berät in dieser Woche den Haushalt 2027.",
        },
    ],
    "zdfheute": [
        {
            "url": "https://example.test/zdf/mietrecht-beschluss",
            "title": "Mietrechtspaket im Bundestag beschlossen",
            "content": (
                "Das Mietrechtspaket ist im Bundestag beschlossen. Bei Indexmieten zählt der "
                "Anstieg über 3 % künftig nur zur Hälfte."
            ),
        },
    ],
    "sueddeutsche": [
        {
            "url": "https://example.test/sz/mietrecht-bundestag",
            "title": "Bundestag beschließt Mietrechtspaket: mehr Schutz für Mieter",
            "content": (
                "Der Bundestag beschließt das Mietrechtspaket. Mieter können eine Kündigung "
                "wegen Mietschulden künftig öfter durch Nachzahlung abwenden."
            ),
        },
        {
            "url": "https://example.test/sz/haushalt-2027",
            "title": "Haushalt 2027: Streit um den Etat im Bundestag",
            "content": "Im Bundestag beginnt die Beratung über den Haushalt 2027.",
        },
    ],
    "spiegel": [
        {
            "url": "https://example.test/spiegel/mietrechtspaket",
            "title": "Bundestag beschließt Mietrechtspaket gegen Proteste der Vermieter",
            "content": (
                "Der Bundestag hat das Mietrechtspaket beschlossen. Vermieterverbände "
                "kritisieren die Bremse bei Indexmieten."
            ),
        },
    ],
    "taz": [
        {
            "url": "https://example.test/taz/mietrecht-beschlossen",
            "title": "Mietrechtspaket beschlossen: Mieterbund will mehr",
            "content": (
                "Das Mietrechtspaket ist im Bundestag beschlossen. Dem Mieterbund gehen die "
                "Ausnahmen für Kleinvermieter zu weit."
            ),
        },
    ],
    "faz": [
        {
            "url": "https://example.test/faz/mietrecht-bundestag",
            "title": "Mietrechtspaket: Bundestag beschließt Bremse für Indexmieten",
            "content": (
                "Der Bundestag beschließt das Mietrechtspaket mit einer Bremse für Indexmieten "
                "über 3 %. Vermieter warnen vor höheren Risiken."
            ),
        },
        {
            "url": "https://example.test/faz/haushalt-2027",
            "title": "Haushalt 2027: Bundestag beginnt Etatberatung",
            "content": "Der Bundestag beginnt mit der Beratung über den Haushalt 2027.",
        },
    ],
    "welt": [
        {
            "url": "https://example.test/welt/mietrechtspaket",
            "title": "Mietrechtspaket im Bundestag beschlossen: Kritik der Eigentümer",
            "content": (
                "Das Mietrechtspaket ist im Bundestag beschlossen. Eigentümerverbände sehen "
                "mehr Bürokratie für Vermieter."
            ),
        },
    ],
    "jungefreiheit": [
        {
            "url": "https://example.test/jf/mietrecht-bundestag",
            "title": "Bundestag beschließt Mietrechtspaket: Vermieter unter Druck",
            "content": (
                "Der Bundestag hat das Mietrechtspaket beschlossen. Private Vermieter tragen "
                "künftig mehr Risiko bei Mietschulden."
            ),
        },
    ],
    "rbb": [
        {
            "url": "https://example.test/rbb/berlin-schulbau",
            "title": "Berlin: Senat stellt Plan für neue Schulen vor",
            "content": (
                "Der Berliner Senat hat einen Plan für zwölf neue Schulen bis 2030 vorgestellt."
            ),
        }
    ],
    "mieterbund": [
        {
            "url": "https://example.test/mieterbund/stellungnahme",
            "title": "Mietrechtspaket: richtig, aber Ausnahmen überzogen",
            "content": (
                "Die Bremse für Indexmieten über 3 % ist richtig und notwendig. "
                "Die Ausnahmen für Kleinvermieter mit bis zu 3 Wohnungen halten wir für überzogen."
            ),
        }
    ],
    "hausundgrund": [
        {
            "url": "https://example.test/hausundgrund/stellungnahme",
            "title": "Mietrechtspaket: mehr Regulierung, keine neue Wohnung",
            "content": (
                "Die Kappung der Indexmiete über 3 % verlagert das Inflationsrisiko auf die "
                "Vermieter. Keine dieser Regelungen schafft zusätzlichen Wohnraum."
            ),
        }
    ],
}

# Social posts for offline runs, shaped like each platform's public API answer.
SOCIAL_FIXTURES_DE: dict[str, object] = {
    "mastodon:bundestag": [
        {
            "id": "dm1",
            "content": "<p>Bundestag beschließt das Mietrechtspaket, Indexmieten gebremst</p>",
            "url": "https://example.test/@anna/dm1",
            "created_at": "2026-12-21T08:00:00Z",
            "account": {"acct": "anna@example.test"},
            "favourites_count": 3,
        },
    ],
    "bluesky:mietrecht": {
        "posts": [
            {
                "uri": "at://did:example:ben/app.bsky.feed.post/db1",
                "author": {"handle": "ben.example.test"},
                "record": {"text": "Mietrechtspaket beschlossen: was es für Mieter bedeutet"},
                "likeCount": 7,
                "indexedAt": "2026-12-21T09:00:00Z",
            },
        ]
    },
    "reddit:de": (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<entry><id>t3_d1</id><title>Bundestag beschließt Mietrecht: Indexmieten gedeckelt"
        "</title>"
        '<link href="https://example.test/r/de/d1"/>'
        "<author><name>/u/clara</name></author>"
        "<updated>2026-12-21T10:00:00+00:00</updated></entry>"
        "</feed>"
    ),
}
