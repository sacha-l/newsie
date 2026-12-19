"""Tracing engine v1: shared facts (roots), claims (leaves), links, positions, forks.

Pure functions over a topic corpus. No network, no LLM: every step is a plain rule,
so the same corpus always gives the same page. See docs/presidentielle-2027.md.
"""

from newsie.tracing.engine import trace
from newsie.tracing.model import Corpus, TopicTrace, load_corpus

__all__ = ["Corpus", "TopicTrace", "load_corpus", "trace"]
