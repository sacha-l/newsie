# POC: the three branches as one pipeline

Branch `poc/combined` joins the work so far into one run, from feeds to traced topic pages:

| From | What it brings |
|---|---|
| `engine/retraites-v1` (base) | Présidentielle 2027 framing, French tracing engine (facts, claims, links, forks, omissions), pensions corpus, topic page |
| `cursor-rework` (PR #3) | Event joins that need a shared occurrence, event board, social feeds (Bluesky, Mastodon), English headlines |
| `research/tracing-engine` | Research design (now [`research-design.md`](research-design.md)), tracing plan with the coverage gate, rent-reform demo |
| `main` / `newsie-scraping-v1` | Ingest, full text, origins, claims, evidence labels, guardrails, HITL (already in all three) |

## What a run does

```
60 French sources ─► ingest ─► origins ─► embed ─► events
                                                    │
                     coverage per source ◄──────────┤
                     coverage gate per event ◄──────┤  6+ independent origins, 3+ spectrum positions
                                                    │
Bluesky · Mastodon · Reddit · X ─► posts linked to events (attention, never evidence)
                                                    │
live articles routed to topics (keywords) ─► tracing engine ─► topic pages
                                                    │
                                     build/poc/index.html  (edition page)
                                     build/poc/<topic>.html (one per topic)
                                     build/poc/poc.json     (numbers for checks)
```

```bash
uv run newsie poc                    # offline: invented fixtures, no network, no keys
uv run newsie poc --live             # real feeds and social posts
uv run newsie poc --live --edition de
uv run newsie validate-sources --edition fr --json source-health.json
```

Or run the **source health** workflow from the GitHub Actions tab. It checks every feed and uploads the report together with a live POC build.

## Editions: France and Deutschland

An edition is a region and its language together. Each one has its own:

| | France | Deutschland |
|---|---|---|
| Sources | `data/sources_fr.yaml` (60, 49 origins) | `data/seed_sources.yaml` (41, 41 origins) |
| Social feeds | `data/social_fr.yaml` | `data/social_de.yaml` |
| Topics | `data/topics/fr/` (pensions) | `data/topics/de/` (Mietrechtspaket II) |
| Interface | French | German |
| Offline fixtures | `adapters/fixture_fr.py` | `adapters/fixture_de.py` |

`newsie poc` builds both side by side (`<out>/fr/`, `<out>/de/`) with links between them and a front door at `<out>/index.html` that opens the French edition. Interface strings live in `src/newsie/i18n.py`; the pages get them as JSON and never mix languages. A topic's `language` field (`fr` or `de`) picks the tracing engine's word rules: stop words, stems, and German dates such as "am 17. Dezember".

The German registry gained what it lacked for a fair spectrum: outlets on the right (Junge Freiheit, Tichys Einblick, Cicero) and more on the left (nd, der Freitag, junge Welt), the tenant and landlord associations (Deutscher Mieterbund, Haus & Grund), the trade-union and employer federations (DGB, BDA), three economic institutes (IW, DIW, ifo) and Destatis. Their feed addresses are unverified like the French ones; run `newsie validate-sources --edition de`.

The German topic is the rent-law reform from the research branch's worked example, written as a corpus from its four real sources. A wire report of the law's text is marked `facts: true`, so its sentences can be facts until the official text is online. Sentences that repeat an official fact count as reporting it.

Engine changes that came with the second language:
- Figures match only with the same unit: "3 %" and "3 Wohnungen" are different figures.
- A live article from a speaker already in the topic corpus drops the sentences that speaker already says there, so a claim never shows twice.

## Published edition

https://newsie-git-poc-combined-sachalanskys-projects.vercel.app

Vercel builds this branch with `scripts/vercel_build.sh` (see `vercel.json`): a live run of both editions, at most 20 minutes. An edition whose live run finds no article is replaced by its example run, and the page says which one you are reading. Set `X_BEARER_TOKEN` in the Vercel project to add X. The FastAPI app in `api/` is left out of this branch's deploys (`.vercelignore`); `main` keeps its own setup.

The edition page is one newspaper, readable along four axes:

- **Événement**: the front page. The lead story carries its fork (a shared fact, with each position's reading of it), and every story has a strip showing which positions covered it, left to right, with outlet initials.
- **Position**: rows are events, columns are the five spectrum positions. Read across a row to see one event through five positions.
- **Source**: every source by type, its written placement, and what it returned this run.
- **Réseaux**: posts by platform, each with its link and the event it was matched to.

## Sources (French edition)

`data/sources_fr.yaml` holds 60 sources, 49 independent origins once publisher groups count once:

- **28 news desks** covering left, centre-left, centre, centre-right and right, plus public broadcasters and regional dailies
- **13 opinion sites and think tanks**, whose sentences become claims
- **10 parties**, one row each, the same treatment for all: LFI, PCF, PS, Les Écologistes, Renaissance, MoDem, Horizons, LR, RN, Reconquête
- **9 official sources**, whose sentences become shared facts, proposed and then approved: Vie publique (news, laws, speeches), Sénat, INSEE, Cour des comptes, Assemblée nationale, government

Each row says how its feed address was found (`feed_check`). Feed addresses come from publishers' feed pages, public feed directories or the site's standard pattern. **None was fetched while building this**, because news sites were out of reach from the build environment. Run the health check before trusting any feed. Expect a few addresses to need fixing, mostly those marked `unverified`.

Equal treatment applies to sources as well as positions. A party or outlet whose feed fails keeps its row, and the health report shows the failure.

## Social feeds

`data/social_fr.yaml` (and `social_de.yaml` for Germany): search terms, Bluesky search (French), Mastodon hashtag timelines on four French-speaking instances, Reddit (r/france, r/francepolitique, r/actualite; general posts are kept only when they mention a political term), and X recent search when `X_BEARER_TOKEN` is set.

- Calls are bounded (`max_calls`), and each platform gets an equal share of the budget, so one slow platform can't starve the others.
- A host that refuses once is not asked again in the same run.
- Posts are linked to an event only when they share at least two content words with it. Unlinked posts are listed as "circulating without coverage".
- Posts never count as origins, sources or evidence (the rule from every branch).

## The coverage gate

From the tracing plan: tracing is expensive, so it runs only on events covered by at least 6 independent origins across at least 3 of the 5 spectrum positions. Below the gate, the event shows headlines only. Above it, the event links to the traced topic page when one matches, or says that no topic is set up for it yet.

## Live-fed tracing

Ingested articles join a topic when their title contains one of the topic's `keywords`, or their text contains two. Official sources become fact candidates, news desks count toward "reported by", and opinion sources and parties become claims, placed in a position by the topic's cue phrases.

- A live official sentence that repeats a fact the topic already has counts as one more source for that fact, not as a second fact.
- New facts from live official sources show **"à valider"** until a person approves them. Approval is still not wired to the HITL path; that is the next step.

## Keyless runs

Without `OPENAI_API_KEY`, events are formed with shared-word embeddings (`LexicalEmbeddingProvider`, threshold 0.4) instead of random hash vectors. Before this, `newsie live` could not group articles into events without a key. The join rule from PR #3 still has to agree before two articles merge.

## Not done yet

- **Feed health:** run the check and fix the failing addresses.
- **Fact approval:** wire approve/reject for "à valider" facts into `hitl.py` and the Telegram review.
- **More topics:** one YAML per question in `data/topics/` (6–8 planned), each with `keywords`.
- **Claim extraction:** live claims are still whole sentences matched by cue phrases. The planned LLM step goes here.
- **Social baselines:** posts are not stored between runs yet, so there is no "trending against its usual level".
