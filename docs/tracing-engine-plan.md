# Plan: building the tracing engine on what exists

How to get from the current digest (`main`) and the open rework (PR #3) to the tracing engine described in the [README](../README.md). Each phase ends with something you can check.

## What we already have

| Piece | Where | Reused as |
|-------|-------|-----------|
| RSS + full-text fetch, paywall `partial` flag | `adapters/`, `pipeline.ingest` | The scraper that feeds the engine |
| Origin detection (wire copies, publisher groups) | `origins.py` | Counting independent support for a root |
| Story clustering | `cluster.py` | One story per event |
| Claims with character spans and speaker | `claims.py` | Leaves |
| Stance + fixed-rule evidence labels | `evidence.py` | Support for roots; contradiction detection |
| Omitted claims | `evidence.omitted_claims` | Divergence by selection (omission) |
| Citation validator | `citations.py` | Every leaf and root must point at stored text |
| HITL approve path | `hitl.py` | Approving roots |
| Budgets, loop guards, kill switch | `guardrails.py` | Unchanged |

From PR #3, worth keeping: event joins that need a shared occurrence, finer claim kinds (allegation, analysis, prediction, opinion), and the direct / partial / context support relation.

## One pipeline, three layers

The three pieces built so far are not competing products. They are three depths of the same pipeline, run as a funnel:

| Layer | Came from | Input | Job | Cost |
|-------|-----------|-------|-----|------|
| **1. Headline digest** | the original digest | headlines + outlet tags | Breadth: what happened today, who covered it. The front page. | Cheap, every article |
| **2. Events** | PR #3 | headlines + leads | Decide which articles describe the same occurrence. The event is the container the reader opens, and its shared occurrence is the first root. | Cheap, every article |
| **3. Tracing** | the research | full text, chunked into claims | Depth: roots, leaves, links, divergence, forks. | Expensive, only events that pass the coverage gate |

```mermaid
flowchart LR
  H[Headlines_all_articles] --> E[Events]
  E --> G{Coverage_gate}
  G -->|"6+ origins, 3+ positions"| T[Full_text_tracing]
  G -->|below| D[Headline_digest_only]
  T --> P[Story_page]
  D --> P
```

How the tiers map onto the research:

- **Reporting and official sources** supply roots: what happened, what was said, the figures.
- **Opinion sources** (editorials, party sites) supply leaves, measured against those roots. That is the divergence from factual evidence.
- **Outlet tags stay, as context, never as a score.** PR #3 dropped publisher placement to avoid scoring outlets. The engine needs to know which value system a leaf grows from, so the tag comes back as a labelled, disputable attribute (`spectrum_basis`), shown with the leaf and never used to rank anyone.

## Phase 0 — Settle the base (days)

- Done on this branch: PR #3's engine commit (event joins, claim kinds, support relations) is cherry-picked here, and the RSS test no longer depends on the date.
- Split the rest of PR #3: the event board can follow; move the social feeds, English headlines and trending topics into a separate PR.
- Rewrite `docs/product.md` so it doesn't rule out the web of claims or the per-outlet value systems.

- Let new branches be created (the `mainrule` ruleset currently blocks it on every branch) and merge this README branch.

**Done when:** `main` has the PR #3 core, tests pass on any date, and this plan is on `main`.

## Phase 1 — Sources, the real bottleneck (1–2 weeks)

- Run `newsie validate-sources` on every source and store a per-source **full-text rate** (share of articles that are not `partial`).
- Add a per-story **coverage metric**: number of independent origins with full text, and how many spectrum positions they cover.
- Add primary sources as candidate roots: Bundestag plenary transcripts, the DIP documentation system, government and Senate press releases.
- Fill the spectrum: at least one free full-text source on the right besides a party site, and more than taz on the left. Decide whether a few paid subscriptions are cheaper than working around paywalls.
- Use GDELT to discover coverage of an event across outlets, and Common Crawl News to fill in past text for tests.
- **Keep full text out of git.** The repo is public; store bodies in Supabase and keep only ids, spans and short quotes in checked-in fixtures.

**Done when:** on most days at least one story has ≥ 6 independent full-text origins across ≥ 3 spectrum positions.

## Phase 2 — One gold event by hand (1 week)

- Pick one real event with 5–10 full articles across value systems.
- Annotate by hand: roots (with passages), leaves, links with a scheme or "default inference", divergence type for each split, and the forks.
- Settle the starting scheme set here, using what actually shows up.

**Done when:** `data/gold/` holds one fully annotated event that later phases are tested against.

## Phase 3 — Roots (1–2 weeks)

- New `roots.py`: propose roots from claim clusters that are `fact`/`observation`, supported across ≥ 2 spectrum positions or by an official primary source.
- Each root carries its source span. A person approves, edits or rejects it through the HITL path; the decision is logged.
- Migration: `roots` table (see README data model).

**Done when:** on the gold event, proposed roots cover the hand-annotated ones and the reviewer can approve them in one pass.

## Phase 4 — Links and schemes (2 weeks)

- New `links.py`: for each leaf, find the root(s) it rests on and label the scheme from the small set, or `other`.
- Any step the model fills in is stored with `is_default_inference = true` and shown as a guess.
- Attach each leaf to a value system (outlet or party), via `leaf_values`.

**Done when:** link accuracy on the gold event is measured and reported, with guesses counted separately.

## Phase 5 — Divergence and forks (1 week)

- Classify each split between outlets as interpretation, selection (including omission) or contradiction.
- New `forks.py`: the root where two value systems' chains separate.

**Done when:** the forks found on the gold event match the hand-annotated ones.

## Phase 6 — The story page (1 week)

- One page per story: shared roots on top, each outlet's version below, forks highlighted, every leaf clickable to its passage. Short quotes and a link, never the full article.
- Reuses the existing web app and PR #3's event board.

## Phase 7 — The two tests

- Test 1 (prediction) and Test 2 (auditability) from the README, against a plain-LLM baseline.
- Needs the open calls made first: who annotates, sample size, and the pass rate that counts as good enough.

## Risks

- **Not enough full-text, spectrum-wide coverage.** Phase 1 is a gate; don't build Phases 3–5 at scale before it passes.
- **Heuristics where a model is needed.** Event joins and claim kinds in PR #3 are word rules. They are fine as a fallback, but the gold event will show where they break.
- **Root bias accusations.** Mitigated by human approval, logged decisions, and showing every step.
