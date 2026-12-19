from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

from newsie.adapters.base import FetchContext
from newsie.adapters.rss import RssAdapter
from newsie.domain import AdapterKind, Source, SourceTier

SAMPLE_FEED_TEMPLATE = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<title>Test</title>
<item>
  <title>Hello Berlin</title>
  <link>https://example.test/rss/1</link>
  <description>Body text</description>
  <pubDate>{published}</pubDate>
</item>
</channel></rss>
"""


def test_rss_adapter_parses_feed() -> None:
    published = format_datetime(datetime.now(UTC) - timedelta(hours=1))
    feed = SAMPLE_FEED_TEMPLATE.format(published=published)
    adapter = RssAdapter(fetch_text_fn=lambda _url: feed)
    source = Source(
        id="t",
        name="T",
        homepage_url="https://example.test",
        feed_url="https://example.test/feed.xml",
        adapter=AdapterKind.RSS,
        tier=SourceTier.REPORTING,
    )
    ctx = FetchContext(
        deadline=datetime.now(UTC),
        max_articles=10,
        lookback_hours=18,
    )
    items = adapter.fetch(source, ctx)
    assert len(items) == 1
    assert items[0].title == "Hello Berlin"
    assert "Body text" in items[0].content_text
