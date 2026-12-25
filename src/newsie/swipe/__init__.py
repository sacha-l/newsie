"""France 2027 swipe labeling: stance tags for the tracing engine + party match."""

from newsie.swipe.cards import DECK_SIZE, SwipeCard, build_deck, load_topic_cards
from newsie.swipe.match import PartyMatch, match_parties
from newsie.swipe.parties import FR_PARTIES, Party
from newsie.swipe.repository import StanceTag, StanceTagStore, export_tags_for_engine

__all__ = [
    "DECK_SIZE",
    "FR_PARTIES",
    "Party",
    "PartyMatch",
    "StanceTag",
    "StanceTagStore",
    "SwipeCard",
    "build_deck",
    "export_tags_for_engine",
    "load_topic_cards",
    "match_parties",
]
