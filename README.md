# Newsie

**Where opinions split, traced back to the evidence.**

Newsie shows where opinions on a question diverge, and traces each opinion back to the factual evidence it rests on. For each question, one page shows the facts every side has to deal with, the positions people argue from those facts, and the exact point where they **fork**. Every box can be clicked down to the passage it comes from.

The first version is built around the 2027 French presidential election (first round 18 April, second round 2 May 2027). The election is the testing ground, not the product: it brings a lot of argued opinion on a few big questions in a short time. The engine itself is about divergence and evidence, not about candidates.

It doesn't tell you who is right or who to vote for. It shows which values lead each position to its conclusion, and lets you check every step.

> **Read the POC edition: https://newsie-git-poc-combined-sachalanskys-projects.vercel.app**
> Two editions, **France** (French sources, French interface) and **Deutschland** (German sources, German interface), with a switch in the masthead. Each reads like a newspaper: by event, by position (left to right), by source or by social network. Vercel rebuilds it on every push to `poc/combined`, from live feeds when they answer. Otherwise it shows the example edition, and the page says so.

> **POC branch (`poc/combined`):** the three branches (`engine/retraites-v1`, `cursor-rework`, `research/tracing-engine`) are joined into one run: 60 French sources and social feeds → events → coverage gate → live-fed tracing → topic pages. `uv run newsie poc` (offline) or `uv run newsie poc --live`. See [`docs/poc.md`](docs/poc.md).

> **Status:** planning and foundations. The scraping and claim pipeline works; the topic pages and the fact/claim/fork engine are being built. The plan is in [`docs/presidentielle-2027.md`](docs/presidentielle-2027.md).

---

## What a topic page shows

| On the page | Where it comes from |
|---|---|
| **Shared facts**, each with "reported by N independent sources" | Official sources: INSEE, Cour des comptes, Conseil d'orientation des retraites, Haut Conseil des finances publiques, Banque de France, Eurostat, Légifrance |
| **Positions**, each made of claims linked to the fact(s) they rest on | Opinion pieces (*tribunes*), think-tank notes, candidates' and parties' statements: anyone arguing a position. A source is a speaker, not a team |
| **The fork**: same fact, opposite readings | Computed from the links |
| **Omissions**: a shared fact a position never addresses | Computed from the links |
| Steps the engine filled in itself, marked **"guess"** | The engine |

News outlets are used to find what is being debated and when, with short quotes and links only.

What Newsie will **not** do: score, rank or predict; give voting advice; reproduce full articles.

A worked example of the format, built by hand from four real sources on Germany's December 2026 rent reform, is on the research branch: [interactive demo](https://claude.ai/artifact/Sz88DgZq9PZdC21zUdFGP9) · [source](https://github.com/sacha-l/newsie/blob/research/tracing-engine/docs/demo/rent-reform.html). The first French topic page will be built the same way and tested with readers before the engine is automated.

## How it works

```mermaid
flowchart LR
  Ingest[Ingest_RSS_and_full_text] --> Origins[Wire_copies_count_once]
  Origins --> Claims[Claims_with_source_spans]
  Claims --> Evidence[Stance_and_evidence_labels]
  Official[Official_sources] --> Roots[Shared_facts]
  Roots --> HITL{Human_approval}
  Evidence --> Links[Link_claims_to_facts]
  HITL --> Links
  Links --> Forks[Forks_and_omissions]
  Forks --> Page[Topic_page]
```

**Built and reused** (from the first version of Newsie):
- RSS-first ingest with HTTP and Playwright fallback, full-text extraction, and a `partial` flag for paywalled teasers
- Origin detection: wire copies and outlets in one publisher group count as one source
- Claim extraction with character spans, claim type and speaker
- Event joins that need a shared occurrence, not just shared words (PR #3)
- Stance per claim and passage, with labels computed from counts by a fixed rule
- Citation validator, human approval path, budgets, loop guards and a kill switch

**Tracing engine v1** (`src/newsie/tracing/`, branch `engine/retraites-v1`): reads a French topic corpus (`data/topics/fr/retraites.yaml`) and produces shared facts with independent-source counts, claims grouped by position, claim-to-fact links (explicit when a figure is repeated, otherwise marked as a guess), forks, omissions and claims that rest on no shared fact, then renders the topic page. Every step is a plain rule, so the same corpus always gives the same page. Fact approval is mocked in v1.

**Still to build** (see the plan): feeding the engine from live ingest instead of a hand-written corpus, an LLM step for claim extraction, and human approval of facts.

## The method behind it

The engine follows a simple model from argumentation research. **Shared facts** are the data. **Claims** are what each side concludes. The **link** between them is the reasoning, often left unstated. The structure is a web, not a tree: one claim can rest on several facts.

- Toulmin (1958): data, claim and the warrant linking them
- Dung (1995); Cayrol and Lagasquie-Schiex (2005): claims that attack and support each other
- Habernal et al. (2018); Boltužić and Šnajder (2016): unstated steps are subjective, so **guessed steps are always marked**
- Entman (1993): framing as choosing which facts to make salient, which is how **omissions** are found
- IBM Key Point Analysis: grouping many claims into a few points with counts
- NewsCube (2009), Perspectrum (2019): the closest earlier systems

The full research notes, the reasoning-scheme catalogue and the validation tests are on [`research/tracing-engine`](https://github.com/sacha-l/newsie/tree/research/tracing-engine). They are pulled into this version only when it needs them.

## Neutrality rules

1. Every position gets the same treatment on every question.
2. No scores, rankings or "who's right".
3. Every shared fact links to an official source; disputed figures are shown as disputed.
4. Who approved each fact, and when, is shown on the page.
5. Claim summaries use each position's own terms and get a second review.
6. A visible way to report an error, with corrections logged.

## Previous versions

| Branch | What it holds |
|---|---|
| [`newsie-scraping-v1`](https://github.com/sacha-l/newsie/tree/newsie-scraping-v1) | The first version: a private Berlin and Germany political digest (RSS ingest, clusters, perspectives, divergence, Telegram review). The scraping foundation this version reuses. |
| [`research/tracing-engine`](https://github.com/sacha-l/newsie/tree/research/tracing-engine) | The research design: roots, leaves, links and forks; reasoning schemes; validation tests; the rent-reform demo. Updated as new research comes in. On `poc/combined` it is [`docs/research-design.md`](docs/research-design.md). |
| [`cursor-rework`](https://github.com/sacha-l/newsie/tree/cursor-rework) (PR #3) | The events rework. Its engine core is included here. On `poc/combined`, its social feeds and event board are included too. |

## Running it

```bash
uv sync --group dev
uv run newsie poc                               # both editions, offline -> build/poc/fr/ and build/poc/de/
uv run newsie poc --edition de                  # one edition
uv run newsie poc --live                        # same, with real feeds and social posts
uv run newsie validate-sources --edition fr     # check every French feed
uv run newsie trace                             # tracing engine on the pensions corpus -> build/retraites.html
uv run newsie demo                              # offline: fixtures, hash embeddings, stub LLM
uv run newsie web --host 127.0.0.1 --port 8000  # web UI
uv run newsie live                              # live RSS fetch
uv run pytest -q
uv run ruff check src tests && uv run mypy src
```

Production: Railway workers ↔ Supabase Postgres (+ pgvector) ↔ Telegram review. Environment variables are in `.env.example`, agent rules in [`AGENTS.md`](./AGENTS.md), and the feature log in [`FEATURES.md`](./FEATURES.md).
