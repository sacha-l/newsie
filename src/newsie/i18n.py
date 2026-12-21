"""Interface strings for each edition. An edition is a region and its language together.

Pages get these as JSON and never build sentences from fragments of another language.
Plural entries are [one, many]; "{n}" is replaced by the count.
"""

from __future__ import annotations

from typing import Any

EDITIONS: dict[str, dict[str, str]] = {
    "fr": {"region": "France", "lang": "fr", "label": "France", "tz": "Europe/Paris"},
    "de": {"region": "Deutschland", "lang": "de", "label": "Deutschland", "tz": "Europe/Berlin"},
}

MONTHS = {
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
}
DAYS = {
    "fr": "lundi mardi mercredi jeudi vendredi samedi dimanche",
    "de": "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag",
}

POSITIONS = {
    "fr": {
        "left": "Gauche",
        "centre-left": "Centre gauche",
        "centre": "Centre",
        "centre-right": "Centre droit",
        "right": "Droite",
        "regional": "Régional",
        "official": "Officiel",
        "party": "Parti",
    },
    "de": {
        "left": "Links",
        "centre-left": "Mitte-links",
        "centre": "Mitte",
        "centre-right": "Mitte-rechts",
        "right": "Rechts",
        "regional": "Regional",
        "official": "Amtlich",
        "party": "Partei",
    },
}
TIERS = {
    "fr": {"reporting": "Rédactions", "official": "Sources officielles", "opinion": "Opinion"},
    "de": {"reporting": "Redaktionen", "official": "Amtliche Quellen", "opinion": "Meinung"},
}

# Server-side labels that end up in data.
SERVER = {
    "fr": {
        "to_approve": "à valider (proposé par le moteur)",
        "live_foot": (
            "Page produite par le moteur Newsie à partir du corpus du sujet et des articles "
            "collectés lors de la dernière exécution. Les faits issus de sources officielles "
            "collectées en direct sont proposés par le moteur et restent « à valider » tant "
            "qu'une personne ne les a pas approuvés. Les liens en pointillés sont devinés. Les "
            "positions sont regroupées par ce qui est défendu, non par qui le défend. Aucun "
            "score, aucun classement."
        ),
        "demo_foot": (
            "Version 1 du moteur Newsie, sur un petit corpus de démonstration : résumés en "
            "français de sources publiques, chacun relié à sa source. Les liens en pointillés "
            "sont devinés par le moteur. La validation des faits est simulée dans cette "
            "version. Les positions sont un premier regroupement, par ce qui est défendu et non "
            "par qui le défend. Aucun score, aucun classement."
        ),
    },
    "de": {
        "to_approve": "zu prüfen (vom System vorgeschlagen)",
        "live_foot": (
            "Diese Seite hat Newsie aus dem Themenkorpus und den Artikeln des letzten Laufs "
            "erstellt. Fakten aus live gesammelten amtlichen Quellen schlägt das System vor; "
            "sie bleiben „zu prüfen“, bis ein Mensch sie freigibt. Gestrichelte Verbindungen "
            "sind vom System geraten. Positionen sind danach gruppiert, was vertreten wird, "
            "nicht wer es vertritt. Keine Bewertung, keine Rangliste."
        ),
        "demo_foot": (
            "Version 1 der Newsie-Engine auf einem kleinen Demo-Korpus: deutsche "
            "Zusammenfassungen öffentlicher Quellen, jede mit ihrer Quelle verlinkt. "
            "Gestrichelte Verbindungen sind vom System geraten. Die Freigabe der Fakten ist in "
            "dieser Version simuliert. Positionen sind ein erster Entwurf, gruppiert danach, was "
            "vertreten wird, nicht wer es vertritt. Keine Bewertung, keine Rangliste."
        ),
    },
}

# Strings for the topic page (tracing/topic.html).
TOPIC_UI: dict[str, dict[str, Any]] = {
    "fr": {
        "lede": (
            "Les faits que toutes les positions doivent prendre en compte, pondérés par le "
            "nombre de sources indépendantes qui les rapportent, et pour chacun, les positions "
            'qui s\'appuient dessus. Une <b style="color:var(--claret)">bifurcation</b> : le '
            "même fait, lu dans des directions opposées. Cliquez sur un fait."
        ),
        "stats": ["faits partagés", "affirmations", "bifurcations", "sans fait partagé"],
        "sources": ["{n} source", "{n} sources"],
        "fork": "Bifurcation",
        "fact": "Fait partagé",
        "source": "Source",
        "reported": "rapporté par {n} source(s) indépendante(s)",
        "approved": "validé",
        "guess": "lien deviné",
        "rests": "s'appuie sur ce fait",
        "common": "chiffre commun",
        "none": "Aucune position ne s'appuie sur ce fait pour l'instant.",
        "silent": "N'en parlent pas",
        "positions": "Les positions",
        "unanchored": "Ne s'appuie sur aucun fait partagé",
        "src": "source",
        "back": "Une question, toutes ses positions",
    },
    "de": {
        "lede": (
            "Die Fakten, mit denen jede Position umgehen muss, gewichtet danach, wie viele "
            "unabhängige Quellen sie berichten, und zu jedem Fakt die Positionen, die sich "
            'darauf stützen. Eine <b style="color:var(--claret)">Gabelung</b>: derselbe Fakt, '
            "in entgegengesetzte Richtungen gelesen. Klicken Sie auf einen Fakt."
        ),
        "stats": ["geteilte Fakten", "Behauptungen", "Gabelungen", "ohne geteilten Fakt"],
        "sources": ["{n} Quelle", "{n} Quellen"],
        "fork": "Gabelung",
        "fact": "Geteilter Fakt",
        "source": "Quelle",
        "reported": "berichtet von {n} unabhängigen Quelle(n)",
        "approved": "freigegeben",
        "guess": "geratene Verbindung",
        "rests": "stützt sich auf diesen Fakt",
        "common": "gemeinsame Zahl",
        "none": "Noch stützt sich keine Position auf diesen Fakt.",
        "silent": "Gehen nicht darauf ein",
        "positions": "Die Positionen",
        "unanchored": "Stützt sich auf keinen geteilten Fakt",
        "src": "Quelle",
        "back": "Eine Frage, alle Positionen",
    },
}

# Strings for the edition page (edition.html).
EDITION_UI: dict[str, dict[str, Any]] = {
    "fr": {
        "html_lang": "fr",
        "zero_plural": False,
        "title": "Newsie, édition France",
        "description": (
            "Newsie : l'actualité politique française lue sous plusieurs angles. Pour chaque "
            "événement, qui l'a couvert de la gauche à la droite, où les lectures divergent, "
            "et ce qui circule sur les réseaux."
        ),
        "motto": (
            "L'actualité politique, lue de la gauche à la droite : qui couvre quoi, où les "
            "lectures divergent, et ce qui circule à côté."
        ),
        "edition": "Édition",
        "switch": "Lire l'édition",
        "fold": "Lire par",
        "folds": {
            "une": "Événement",
            "spectre": "Position",
            "sources": "Source",
            "reseaux": "Réseaux",
        },
        "answered": "{a} sources sur {c} ont répondu",
        "origins": ["{n} origine indépendante", "{n} origines indépendantes"],
        "events": ["{n} événement", "{n} événements"],
        "traced": ["dont {n} tracé", "dont {n} tracés"],
        "example": (
            "Édition d'exemple : les articles et les posts de cette page sont inventés pour "
            "tester le moteur. Les liens ne mènent nulle part. Les faits et les positions du "
            "sujet tracé viennent de sources réelles."
        ),
        "no_source": "aucune source",
        "left": "gauche",
        "right": "droite",
        "strip_label": "Couverture de la gauche à la droite",
        "none": "aucune",
        "see_post": "voir le post",
        "margin": [
            "{n} post sur les réseaux à ce sujet, en marge (ne compte jamais comme source)",
            "{n} posts sur les réseaux à ce sujet, en marge (ne compte jamais comme source)",
        ],
        "kick_traced": (
            "Couvert par {o} origines indépendantes sur {p} positions : les lectures sont tracées."
        ),
        "kick_gate": (
            "Assez couvert pour être tracé ; aucun sujet n'est encore ouvert pour cette question."
        ),
        "kick_low": "{o}, {p} : titres seulement pour l'instant.",
        "positions_n": ["{n} position", "{n} positions"],
        "fact_line": (
            "Fait partagé : {src}, rapporté par {n}. Voici comment les positions le lisent :"
        ),
        "sources_n": ["{n} source indépendante", "{n} sources indépendantes"],
        "guessed": "lien deviné par le moteur",
        "source": "source",
        "all_topic": "Tous les faits et toutes les positions sur cette question",
        "fork_label": "Bifurcation",
        "no_events": (
            "Aucun événement dans cette édition. Les sources n'ont rien renvoyé ; "
            "l'état de chaque source est sous « Source »."
        ),
        "articles": ["{n} article", "{n} articles"],
        "question": "La question derrière : {q}",
        "topics_h": "Les questions tracées",
        "topics_sub": (
            "Les faits que toutes les positions doivent prendre en compte, et où elles bifurquent."
        ),
        "topic_line": "{f}, {c}, {k}. {l} documents de cette édition{a}.",
        "facts_n": ["{n} fait partagé", "{n} faits partagés"],
        "claims_n": ["{n} affirmation", "{n} affirmations"],
        "forks_n": ["{n} bifurcation", "{n} bifurcations"],
        "approve_n": [", {n} fait à valider", ", {n} faits à valider"],
        "margin_h": "En marge",
        "margin_sub": (
            "Ce qui circule sur les réseaux sans qu'aucun événement couvert n'y "
            "corresponde. Attention, pas preuve."
        ),
        "margin_none": "Rien qui circule hors des événements couverts.",
        "grid_event": "Événement",
        "grid_empty": "Pas de titre",
        "origins_short": ["{n} origine", "{n} origines"],
        "traced_short": ", tracé",
        "state_items": ["{n} article", "{n} articles"],
        "state_partial": ", {n} partiel(s)",
        "state_empty": "rien de récent",
        "state_error": "pas de réponse",
        "error": "Erreur",
        "posts_read": ["{n} post lu", "{n} posts lus"],
        "calls": ["{n} appel", "{n} appels"],
        "posts_line": "{p} en {c}.",
        "about": "à propos de « {e} »",
        "no_posts": "Aucun post.",
        "notes": {
            "une": (
                "Les événements du jour, du plus couvert au moins couvert. La bande sous "
                "chaque titre montre quelles positions l'ont couvert, de la gauche à la "
                "droite, avec les initiales des médias. Un événement est tracé quand au "
                "moins {o} origines indépendantes, sur au moins {p} positions, le couvrent."
            ),
            "spectre": (
                "Chaque ligne est un événement, chaque colonne une position. Lisez une "
                "ligne pour voir le même événement par cinq bouts. Une case vide est "
                "une absence de titre, pas un jugement."
            ),
            "sources": (
                "Toutes les sources de l'édition, par type, avec ce qu'elles ont "
                "renvoyé cette fois. La position de chaque source est un jugement "
                "éditorial écrit et discutable, jamais utilisé pour classer."
            ),
            "reseaux": (
                "Ce qui circule sur Bluesky, Mastodon, Reddit et X (avec une clé). Les "
                "posts sont montrés tels quels, avec leur lien, et ne comptent jamais "
                "comme source ni comme preuve."
            ),
        },
        "colophon": [
            (
                "Newsie ne classe pas les sources et ne dit pas qui a raison. Il compte les "
                "origines indépendantes : les reprises d'une même dépêche et les titres d'un même "
                "groupe comptent une fois."
            ),
            (
                "Les faits proposés à partir de sources officielles collectées en direct restent "
                "« à valider » tant qu'une personne ne les a pas approuvés. Les liens devinés par "
                "le moteur sont en pointillés."
            ),
            "Code et méthode :",
        ],
    },
    "de": {
        "html_lang": "de",
        "zero_plural": True,
        "title": "Newsie, Ausgabe Deutschland",
        "description": (
            "Newsie: deutsche Politik aus mehreren Blickwinkeln. Zu jedem Ereignis: wer "
            "darüber berichtet hat, von links bis rechts, wo die Lesarten auseinandergehen, "
            "und was in sozialen Netzwerken kursiert."
        ),
        "motto": (
            "Politische Nachrichten, von links bis rechts gelesen: wer worüber berichtet, wo "
            "die Lesarten auseinandergehen, und was nebenher kursiert."
        ),
        "edition": "Ausgabe",
        "switch": "Ausgabe lesen",
        "fold": "Lesen nach",
        "folds": {
            "une": "Ereignis",
            "spectre": "Position",
            "sources": "Quelle",
            "reseaux": "Netzwerke",
        },
        "answered": "{a} von {c} Quellen haben geantwortet",
        "origins": ["{n} unabhängiger Ursprung", "{n} unabhängige Ursprünge"],
        "events": ["{n} Ereignis", "{n} Ereignisse"],
        "traced": ["davon {n} nachverfolgt", "davon {n} nachverfolgt"],
        "example": (
            "Beispielausgabe: Die Artikel und Beiträge auf dieser Seite sind erfunden, um das "
            "System zu testen. Die Links führen nirgendwohin. Die Fakten und Positionen des "
            "nachverfolgten Themas stammen aus echten Quellen."
        ),
        "no_source": "keine Quelle",
        "left": "links",
        "right": "rechts",
        "strip_label": "Berichterstattung von links bis rechts",
        "none": "keine",
        "see_post": "Beitrag ansehen",
        "margin": [
            "{n} Beitrag in sozialen Netzwerken dazu, am Rand (zählt nie als Quelle)",
            "{n} Beiträge in sozialen Netzwerken dazu, am Rand (zählen nie als Quelle)",
        ],
        "kick_traced": (
            "Berichtet von {o} unabhängigen Ursprüngen aus {p} Positionen: die "
            "Lesarten sind nachverfolgt."
        ),
        "kick_gate": (
            "Genug Berichterstattung zum Nachverfolgen; zu dieser Frage gibt es noch kein Thema."
        ),
        "kick_low": "{o}, {p}: vorerst nur Schlagzeilen.",
        "positions_n": ["{n} Position", "{n} Positionen"],
        "fact_line": "Geteilter Fakt: {src}, berichtet von {n}. So lesen ihn die Positionen:",
        "sources_n": ["{n} unabhängigen Quelle", "{n} unabhängigen Quellen"],
        "guessed": "Verbindung vom System geraten",
        "source": "Quelle",
        "all_topic": "Alle Fakten und alle Positionen zu dieser Frage",
        "fork_label": "Gabelung",
        "no_events": (
            "Keine Ereignisse in dieser Ausgabe. Die Quellen haben nichts "
            "geliefert; den Stand jeder Quelle zeigt „Quelle“."
        ),
        "articles": ["{n} Artikel", "{n} Artikel"],
        "question": "Die Frage dahinter: {q}",
        "topics_h": "Nachverfolgte Fragen",
        "topics_sub": "Die Fakten, mit denen jede Position umgehen muss, und wo sie sich gabeln.",
        "topic_line": "{f}, {c}, {k}. {l} Dokumente aus dieser Ausgabe{a}.",
        "facts_n": ["{n} geteilter Fakt", "{n} geteilte Fakten"],
        "claims_n": ["{n} Behauptung", "{n} Behauptungen"],
        "forks_n": ["{n} Gabelung", "{n} Gabelungen"],
        "approve_n": [", {n} Fakt zu prüfen", ", {n} Fakten zu prüfen"],
        "margin_h": "Am Rand",
        "margin_sub": (
            "Was in sozialen Netzwerken kursiert, ohne dass ein berichtetes "
            "Ereignis dazu passt. Aufmerksamkeit, kein Beleg."
        ),
        "margin_none": "Nichts, was außerhalb der berichteten Ereignisse kursiert.",
        "grid_event": "Ereignis",
        "grid_empty": "Keine Schlagzeile",
        "origins_short": ["{n} Ursprung", "{n} Ursprünge"],
        "traced_short": ", nachverfolgt",
        "state_items": ["{n} Artikel", "{n} Artikel"],
        "state_partial": ", {n} unvollständig",
        "state_empty": "nichts Aktuelles",
        "state_error": "keine Antwort",
        "error": "Fehler",
        "posts_read": ["{n} Beitrag gelesen", "{n} Beiträge gelesen"],
        "calls": ["{n} Abruf", "{n} Abrufen"],
        "posts_line": "{p} in {c}.",
        "about": "zu „{e}“",
        "no_posts": "Keine Beiträge.",
        "notes": {
            "une": (
                "Die Ereignisse des Tages, vom meistberichteten zum am wenigsten "
                "berichteten. Das Band unter jeder Schlagzeile zeigt, welche Positionen "
                "darüber berichtet haben, von links bis rechts, mit den Kürzeln der Medien. "
                "Ein Ereignis wird nachverfolgt, wenn mindestens {o} unabhängige Ursprünge "
                "aus mindestens {p} Positionen darüber berichten."
            ),
            "spectre": (
                "Jede Zeile ist ein Ereignis, jede Spalte eine Position. Lesen Sie eine "
                "Zeile, um dasselbe Ereignis aus fünf Richtungen zu sehen. Ein leeres "
                "Feld heißt: keine Schlagzeile, kein Urteil."
            ),
            "sources": (
                "Alle Quellen der Ausgabe, nach Art, mit dem, was sie diesmal geliefert "
                "haben. Die Einordnung jeder Quelle ist ein schriftlich begründetes, "
                "anfechtbares redaktionelles Urteil und dient nie einer Rangliste."
            ),
            "reseaux": (
                "Was auf Bluesky, Mastodon, Reddit und X (mit Schlüssel) kursiert. "
                "Beiträge erscheinen unverändert mit Link und zählen nie als Quelle "
                "oder Beleg."
            ),
        },
        "colophon": [
            (
                "Newsie ordnet Quellen nicht in eine Rangliste und sagt nicht, wer recht hat. Es "
                "zählt unabhängige Ursprünge: Übernahmen derselben Agenturmeldung und Titel "
                "derselben Verlagsgruppe zählen einmal."
            ),
            (
                "Fakten aus live gesammelten amtlichen Quellen bleiben „zu prüfen“, bis ein "
                "Mensch sie freigibt. Vom System geratene Verbindungen sind gestrichelt."
            ),
            "Code und Methode:",
        ],
    },
}


def edition_ui(edition: str) -> dict[str, Any]:
    return EDITION_UI.get(edition, EDITION_UI["fr"])


def topic_ui(lang: str) -> dict[str, Any]:
    return TOPIC_UI.get(lang, TOPIC_UI["fr"])
