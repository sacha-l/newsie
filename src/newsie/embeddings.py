"""Embedding providers — production OpenAI + deterministic hash for demos."""

from __future__ import annotations

import hashlib
import math
import re
import struct
import unicodedata
from datetime import UTC, datetime
from typing import Protocol

from newsie.config import Settings
from newsie.domain import Article, ArticleEmbedding


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbeddingProvider:
    """Offline deterministic embeddings for demos/tests (no API)."""

    def __init__(self, dim: int = 1536) -> None:
        self.dim = dim
        self.token_usage = 0
        self.last_call_tokens = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.last_call_tokens = 0
        self.token_usage = 0
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        seed = hashlib.sha256(text.encode("utf-8")).digest()
        values: list[float] = []
        counter = 0
        while len(values) < self.dim:
            block = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
            for i in range(0, len(block) - 3, 4):
                raw = struct.unpack(">I", block[i : i + 4])[0]
                values.append((raw / 2**32) * 2.0 - 1.0)
                if len(values) >= self.dim:
                    break
            counter += 1
        # L2 normalize
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]


_LEX_WORD = re.compile(r"[a-zà-öø-ÿœæß]{4,}", re.IGNORECASE)
_LEX_STOP = frozenset(
    """
    alors après aussi avant avec cette comme dans depuis elle entre être leur mais même
    nous pour sans selon sera sont sous tout tous très vers vous dont ainsi encore
    aber auch beim dass denn diese eine einem einen einer haben heute ihre kann mehr
    nach nicht noch oder sein sich sind wird with from that this have been their about
    """.split()
)


def _lex_fold(word: str) -> str:
    nfkd = unicodedata.normalize("NFKD", word.lower())
    folded = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    for suffix in ("ions", "ion", "es", "s", "e"):
        if len(folded) > len(suffix) + 4 and folded.endswith(suffix):
            return folded[: -len(suffix)]
    return folded


class LexicalEmbeddingProvider:
    """Offline embeddings from shared words (feature hashing). No API, no randomness.

    Two texts that share content words get a high cosine, so stories can form in
    offline and keyless runs. The join rule in events.py still has to agree.
    """

    def __init__(self, dim: int = 1536) -> None:
        self.dim = dim
        self.token_usage = 0
        self.last_call_tokens = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.last_call_tokens = 0
        self.token_usage = 0
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        values = [0.0] * self.dim
        for raw in _LEX_WORD.findall(text):
            if raw.lower() in _LEX_STOP:
                continue
            word = _lex_fold(raw)
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            values[index] += 1.0
        norm = math.sqrt(sum(v * v for v in values))
        if norm == 0:
            values[0] = 1.0
            return values
        return [v / norm for v in values]


class OpenAIEmbeddingProvider:
    def __init__(self, api_key: str, model: str, dim: int) -> None:
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self.token_usage = 0
        self.last_call_tokens = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        import httpx

        resp = httpx.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts, "dimensions": self.dim},
            timeout=60.0,
        )
        resp.raise_for_status()
        body = resp.json()
        usage = body.get("usage") or {}
        spent = int(usage.get("total_tokens") or 0)
        self.last_call_tokens = spent
        self.token_usage += spent
        data_sorted = sorted(body["data"], key=lambda d: d["index"])
        return [row["embedding"] for row in data_sorted]


def embed_claims(
    texts: list[str],
    provider: EmbeddingProvider,
    *,
    expect_dim: int | None = None,
) -> list[list[float]]:
    """Embed claim strings. Pass expect_dim when a dedicated 512-d model is in use."""
    if not texts:
        return []
    vectors = provider.embed(texts)
    for vector in vectors:
        if expect_dim is not None and len(vector) != expect_dim:
            raise ValueError(f"claim embedding dim mismatch: got {len(vector)}, want {expect_dim}")
    return vectors


def embed_articles(
    articles: list[Article],
    provider: EmbeddingProvider,
    settings: Settings,
) -> list[ArticleEmbedding]:
    if not articles:
        return []
    vectors = provider.embed([f"{a.title}\n{a.content_text}" for a in articles])
    now = datetime.now(UTC)
    out: list[ArticleEmbedding] = []
    for article, vector in zip(articles, vectors, strict=True):
        if len(vector) != settings.embedding_dim:
            raise ValueError(
                f"embedding dim mismatch: got {len(vector)}, want {settings.embedding_dim}"
            )
        out.append(
            ArticleEmbedding(
                article_id=article.id,
                embedding=vector,
                embedding_model=settings.embedding_model,
                embedding_dim=settings.embedding_dim,
                embedded_at=now,
            )
        )
    return out
