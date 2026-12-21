"""Configured social feeds for an edition: Bluesky, Mastodon, Reddit and (with a token) X.

Posts are attention, never evidence. They are stored as raw text with a link, they never
count toward origins or evidence labels, and they are never executed or followed as
instructions. Every run is bounded by `max_calls` and `max_posts`; failures become notes.
"""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import feedparser  # type: ignore[import-untyped]
import httpx
import yaml

from newsie.domain import SocialPost
from newsie.events import content_tokens
from newsie.social_live import plain_text, posts_from_bsky, posts_from_mastodon

ROOT = Path(__file__).resolve().parents[2]
USER_AGENT = "Newsie/0.1 (+https://github.com/sacha-l/newsie)"

# fetch(url, headers) -> (status, body). Injected in tests and offline runs.
Fetch = Callable[[str, dict[str, str]], tuple[int, str]]


@dataclass
class PlatformReport:
    platform: str
    calls: int = 0
    posts: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass
class SocialCollection:
    posts: list[SocialPost]
    urls: dict[str, str]
    reports: list[PlatformReport]
    fetched_at: datetime

    def url_for(self, post: SocialPost) -> str:
        return self.urls.get(post.external_id, "")


def social_config_path(edition: str) -> Path:
    return ROOT / "data" / f"social_{edition}.yaml"


def load_social_config(edition: str) -> dict[str, Any]:
    path = social_config_path(edition)
    if not path.exists():
        return {}
    return dict(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def _fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def is_political(text: str, terms: list[str]) -> bool:
    folded = _fold(text)
    return any(_fold(term) in folded for term in terms)


def http_fetch(timeout: float = 8.0) -> tuple[Fetch, Callable[[], None]]:
    client = httpx.Client(timeout=timeout, follow_redirects=True)

    def fetch(url: str, headers: dict[str, str]) -> tuple[int, str]:
        response = client.get(url, headers={"User-Agent": USER_AGENT, **headers})
        return response.status_code, response.text

    return fetch, client.close


class _Budget:
    def __init__(self, max_calls: int) -> None:
        self.left = max_calls

    def take(self) -> bool:
        if self.left <= 0:
            return False
        self.left -= 1
        return True


def _get(
    fetch: Fetch, url: str, report: PlatformReport, budget: _Budget, headers: dict[str, str]
) -> str | None:
    if not budget.take():
        if "call budget reached" not in report.notes:
            report.notes.append("call budget reached")
        return None
    report.calls += 1
    host = urlsplit(url).netloc
    try:
        status, body = fetch(url, headers)
    except httpx.HTTPError:
        report.notes.append(f"{host} did not answer")
        return None
    if status != 200:
        report.notes.append(f"{host} returned HTTP {status}")
        return None
    return body


def _json(body: str | None, report: PlatformReport, host: str) -> object | None:
    if body is None:
        return None
    try:
        import json

        parsed: object = json.loads(body)
        return parsed
    except ValueError:
        report.notes.append(f"{host} did not return JSON")
        return None


def _bluesky(
    cfg: dict[str, Any],
    terms: list[str],
    fetch: Fetch,
    budget: _Budget,
    moment: datetime,
    lookback: int,
) -> tuple[list[tuple[SocialPost, str]], PlatformReport]:
    report = PlatformReport("bluesky")
    found: list[tuple[SocialPost, str]] = []
    hosts = list(cfg.get("hosts") or ["https://api.bsky.app"])
    lang = str(cfg.get("lang") or "")
    per = int(cfg.get("per_term") or 25)
    since = quote((moment - timedelta(hours=lookback)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    for term in terms:
        for host in list(hosts):
            url = (
                f"{host}/xrpc/app.bsky.feed.searchPosts?q={quote(term)}&sort=latest"
                f"&since={since}&limit={per}" + (f"&lang={lang}" if lang else "")
            )
            payload = _json(
                _get(fetch, url, report, budget, {"Accept": "application/json"}),
                report,
                urlsplit(host).netloc,
            )
            if payload is None:
                if len(hosts) > 1:
                    hosts.remove(host)  # a host that refused once is not asked again
                continue
            found.extend(posts_from_bsky(payload, tag=term, retrieved_at=moment, limit=per))
            break
    report.posts = len(found)
    return found, report


def _mastodon(
    cfg: dict[str, Any], fetch: Fetch, budget: _Budget, moment: datetime
) -> tuple[list[tuple[SocialPost, str]], PlatformReport]:
    report = PlatformReport("mastodon")
    found: list[tuple[SocialPost, str]] = []
    per = int(cfg.get("per_tag") or 20)
    instances = [str(i) for i in cfg.get("instances") or []]
    for tag in cfg.get("tags") or []:
        # One instance per tag is enough when it answers: posts federate between them.
        for instance in list(instances):
            url = f"https://{instance}/api/v1/timelines/tag/{quote(str(tag))}?limit={per}"
            payload = _json(
                _get(fetch, url, report, budget, {"Accept": "application/json"}), report, instance
            )
            if payload is None:
                if len(instances) > 1:
                    instances.remove(instance)
                continue
            found.extend(posts_from_mastodon(payload, tag=str(tag), retrieved_at=moment, limit=per))
            break
    report.posts = len(found)
    return found, report


def posts_from_reddit(
    atom: str, *, subreddit: str, retrieved_at: datetime, limit: int = 25
) -> list[tuple[SocialPost, str]]:
    parsed = feedparser.parse(atom)
    found: list[tuple[SocialPost, str]] = []
    for entry in parsed.entries[:limit]:
        title = plain_text(str(getattr(entry, "title", "") or ""))
        ext = str(getattr(entry, "id", "") or "")
        link = str(getattr(entry, "link", "") or "")
        if not title or not ext:
            continue
        author = str(getattr(entry, "author", "") or "").removeprefix("/u/")
        when = retrieved_at
        stamp = getattr(entry, "updated", None)
        if isinstance(stamp, str):
            try:
                when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                when = retrieved_at
        found.append(
            (
                SocialPost(
                    platform="reddit",
                    external_id=f"reddit:{ext}",
                    author_handle=author,
                    text=title,
                    topic=f"r/{subreddit}",
                    retrieved_at=when,
                ),
                link if link.startswith("https://") else "",
            )
        )
    return found


def _reddit(
    cfg: dict[str, Any], terms: list[str], fetch: Fetch, budget: _Budget, moment: datetime
) -> tuple[list[tuple[SocialPost, str]], PlatformReport]:
    report = PlatformReport("reddit")
    found: list[tuple[SocialPost, str]] = []
    per = int(cfg.get("per_feed") or 25)
    for sub in cfg.get("subreddits") or []:
        url = f"https://www.reddit.com/r/{quote(str(sub))}/new/.rss?limit={per}"
        body = _get(fetch, url, report, budget, {"Accept": "application/atom+xml"})
        if body is None:
            continue
        rows = posts_from_reddit(body, subreddit=str(sub), retrieved_at=moment, limit=per)
        # General subreddits: keep only posts about the edition's political terms.
        found.extend(row for row in rows if is_political(row[0].text, terms))
    report.posts = len(found)
    return found, report


def posts_from_x(
    payload: object, *, query: str, retrieved_at: datetime
) -> list[tuple[SocialPost, str]]:
    if not isinstance(payload, dict):
        return []
    users = {
        str(u.get("id")): str(u.get("username") or "")
        for u in (payload.get("includes") or {}).get("users") or []
        if isinstance(u, dict)
    }
    found: list[tuple[SocialPost, str]] = []
    for row in payload.get("data") or []:
        if not isinstance(row, dict):
            continue
        text = plain_text(str(row.get("text") or ""))
        ext = str(row.get("id") or "")
        if not text or not ext:
            continue
        handle = users.get(str(row.get("author_id")), "")
        metrics = row.get("public_metrics") or {}
        reach = int(metrics.get("like_count") or 0) if isinstance(metrics, dict) else 0
        url = f"https://x.com/{handle}/status/{ext}" if handle else f"https://x.com/i/status/{ext}"
        found.append(
            (
                SocialPost(
                    platform="x",
                    external_id=f"x:{ext}",
                    author_handle=handle,
                    text=text,
                    reach=reach,
                    topic=query,
                    retrieved_at=retrieved_at,
                ),
                url,
            )
        )
    return found


def _x(
    cfg: dict[str, Any], fetch: Fetch, budget: _Budget, moment: datetime, token: str | None
) -> tuple[list[tuple[SocialPost, str]], PlatformReport]:
    report = PlatformReport("x")
    if not token:
        report.notes.append("skipped: set X_BEARER_TOKEN to read X")
        return [], report
    query = str(cfg.get("query") or "")
    per = max(10, min(100, int(cfg.get("per_query") or 50)))
    url = (
        "https://api.x.com/2/tweets/search/recent?query="
        + quote(query)
        + f"&max_results={per}&expansions=author_id&user.fields=username"
        "&tweet.fields=created_at,public_metrics"
    )
    payload = _json(
        _get(fetch, url, report, budget, {"Authorization": f"Bearer {token}"}), report, "api.x.com"
    )
    found = posts_from_x(payload, query=query, retrieved_at=moment)
    report.posts = len(found)
    return found, report


Runner = Callable[[dict[str, Any], _Budget], tuple[list[tuple[SocialPost, str]], PlatformReport]]


def collect_social(
    edition: str,
    *,
    fetch: Fetch | None = None,
    now: datetime | None = None,
    config: dict[str, Any] | None = None,
    x_token: str | None = None,
) -> SocialCollection:
    """Read every configured platform once, within the call budget."""
    cfg = config if config is not None else load_social_config(edition)
    moment = now or datetime.now(UTC)
    close: Callable[[], None] = lambda: None  # noqa: E731
    if fetch is None:
        fetch, close = http_fetch()
    terms = [str(t) for t in cfg.get("terms") or []]
    lookback = int(cfg.get("lookback_hours") or 24)
    token = x_token if x_token is not None else os.environ.get("X_BEARER_TOKEN")
    rows: list[tuple[SocialPost, str]] = []
    reports: list[PlatformReport] = []
    # Each platform that will make calls gets an equal share of the call budget.
    active: list[str] = [n for n in ("bluesky", "mastodon", "reddit") if n in cfg]
    if "x" in cfg and token:
        active.append("x")
    share = max(1, int(cfg.get("max_calls") or 20) // max(1, len(active)))
    runners: tuple[tuple[str, Runner], ...] = (
        ("bluesky", lambda c, b: _bluesky(c, terms, fetch, b, moment, lookback)),
        ("mastodon", lambda c, b: _mastodon(c, fetch, b, moment)),
        ("reddit", lambda c, b: _reddit(c, terms, fetch, b, moment)),
        ("x", lambda c, b: _x(c, fetch, b, moment, token)),
    )
    try:
        for name, run in runners:
            if name not in cfg:
                continue
            got, report = run(dict(cfg.get(name) or {}), _Budget(share))
            rows.extend(got)
            reports.append(report)
    finally:
        close()
    posts: list[SocialPost] = []
    urls: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()
    for post, url in rows:
        key = (post.platform, post.external_id)
        if key in seen:
            continue
        seen.add(key)
        posts.append(post)
        urls[post.external_id] = url
        if len(posts) >= int(cfg.get("max_posts") or 300):
            break
    return SocialCollection(posts=posts, urls=urls, reports=reports, fetched_at=moment)


def link_posts(
    texts: dict[str, str], posts: list[SocialPost], *, min_shared: int = 2
) -> dict[str, list[SocialPost]]:
    """Attach each post to the event or topic whose words it shares most (at least `min_shared`).

    Attention only: a linked post is shown next to the event and never counted as a source.
    """
    keys = {key: content_tokens(text) for key, text in texts.items()}
    out: dict[str, list[SocialPost]] = {key: [] for key in texts}
    for post in posts:
        words = content_tokens(post.text)
        best, best_n = "", 0
        for key, tokens in keys.items():
            shared = len(words & tokens)
            if shared > best_n:
                best, best_n = key, shared
        if best and best_n >= min_shared:
            out[best].append(post)
    return out


def fixture_fetch(edition: str) -> Fetch:
    """Offline fetch: answers from canned payloads, 404 for everything else."""
    import json

    from newsie.adapters.fixture_de import SOCIAL_FIXTURES_DE
    from newsie.adapters.fixture_fr import SOCIAL_FIXTURES_FR

    canned: dict[str, object] = {"fr": SOCIAL_FIXTURES_FR, "de": SOCIAL_FIXTURES_DE}.get(
        edition, {}
    )
    # Which query each canned answer stands for: platform, a word in the URL, payload key.
    routes = (
        ("searchposts", "retraites", "bluesky:retraites"),
        ("searchposts", "mietrecht", "bluesky:mietrecht"),
        ("/timelines/tag/", "/retraites", "mastodon:retraites"),
        ("/timelines/tag/", "/bundestag", "mastodon:bundestag"),
        ("reddit.com/r/", "/r/france/", "reddit:france"),
        ("reddit.com/r/", "/r/de/", "reddit:de"),
    )

    def fetch(url: str, headers: dict[str, str]) -> tuple[int, str]:
        folded = _fold(url)
        for kind, word, key in routes:
            if kind in folded and word in folded and key in canned:
                payload = canned[key]
                return 200, payload if isinstance(payload, str) else json.dumps(payload)
        return 404, ""

    return fetch
