# Newsie v1: Présidentielle 2027

**Where opinions split, traced back to the evidence.**

This branch (`presidentielle-2027`) is the first product version of Newsie. It is built on `main`'s scraping foundation plus PR #3's event core. The full research design (argument schemes, AIF, prediction tests) stays on `research/tracing-engine` and is pulled in only when v1 needs it. `newsie-scraping-v1` keeps `main` as it was before this work.

Election dates: first round Sunday 18 April 2027, second round Sunday 2 May 2027; official campaign from 5 April 2027 (service-public.fr, info.gouv.fr).

---

## 1. What v1 is, in one line

For each big question, one page shows the facts every side has to deal with, the positions argued from them, and the point where they fork. Every box can be clicked down to the passage it comes from.

**The engine is about divergence and evidence, not about the election.** The election is a good environment to build it in: many argued opinions on a few questions, in a short time, with a public that wants to understand them. Candidates are one kind of speaker among others. Nothing in the engine is specific to elections, so the same engine can later run on any debated question.

## 2. Who it is for

- **Voters who want to understand a debate before choosing**, not be told who to vote for.
- **Journalists, students and teachers** who need a fast, sourced map of where positions disagree.

Not for: daily news readers, campaign monitoring, misinformation tracking.

## 3. What the engine provides in v1 (and what it doesn't)

| v1 provides | v1 does not provide |
|---|---|
| A **topic page** per question (6–8 topics) | A daily news feed |
| **Shared facts** from official sources, each with "reported by N independent sources" | Any truth score, confidence score or ranking |
| **Positions**, each made of claims linked to the fact(s) they rest on | Reasoning-scheme labels (Walton), AIF export |
| The **fork**: same fact, opposite readings | Predictions of coverage or results |
| **Omissions**: a shared fact a position never addresses | Voting advice or "which candidate matches you" |
| Steps the engine filled in, marked **"guess"** | Video and social media (later, see §8) |
| **Click-through** to the source passage | Full articles reproduced |
| Weekly refresh, plus updates after big moments (debates, programme launches) | Real-time updates |

## 4. The demo comes first

Before any new engine code, hand-build **one topic page** exactly like the rent-reform demo on the research branch, with real sources.

1. **Topic: pensions (*retraites*)**, decided 19 Dec 2026 because it has the deepest set of usable sources:
   - Shared facts: the COR annual report (11 June 2026, with open data), the Comité de suivi des retraites opinion (9 July 2026), Cour des comptes costings, and the legal status (the 2023 reform is suspended until January 2028).
   - Claims: clearly argued positions on the retirement age (from 60 to 65 or no legal age), contribution periods, minimum pension and funded pensions, argued by think tanks, op-eds, unions, employers and candidates.
   - Benchmarks: existing comparison pages (Institut Montaigne, votons-2027.fr, LCP, Public Sénat) let us check Newsie's page against what others report.
2. Shared facts: 3–5, each from an official source.
3. Positions: group the claims into a few positions by what they argue (for example "keep or raise the age" and "lower the age"), not by who said them. Each position shows two or three of its clearest claims, whoever made them.
4. Mark the fork and any omission.
5. **Test with 5–10 people** from §2. Pass: they can say where the positions split, and why, within about 10 seconds, and can find the source of any box.

Only if it passes do we automate. If it doesn't, change the page, not the engine.

## 5. Inputs

| Role | Sources | Notes |
|---|---|---|
| **Shared facts (roots)** | INSEE, Cour des comptes, Conseil d'orientation des retraites, Haut Conseil des finances publiques, Banque de France, Eurostat, Légifrance / Journal officiel | Free, primary, accepted by every camp. Can be approved quickly. |
| **Claims (leaves)** | Candidates' programmes, speeches and interviews; party documents; published opinion pieces (*tribunes*) and think-tank notes defending a position | Arguments are explicit and values are stated. Think-tank notes are usually free full text. |
| **Context and discovery** | News outlets via RSS | Used to find what's being debated and when, not as the main source of claims. Short quotes and links only (paywalls, press publishers' rights). |

Every source carries a written, disputable note on which value system it speaks from. That note is shown with its claims and never used to rank anyone.

**Timing:** official programmes come late. They are published in the weeks and months before the first round, and the official candidate list only once the Conseil constitutionnel publishes it. Until then, claims come from declared candidates' speeches, interviews and party documents. Pages grow over time.

## 6. What we reuse from `main` and what changes

| Piece | Reuse | Change |
|---|---|---|
| RSS + full-text fetch, `partial` paywall flag | As is | New French source registry (`data/sources_fr.yaml`) |
| Origin detection (wire copies, publisher groups) | As is | Add AFP and French publisher groups |
| Claims with character spans and speaker | As is | French attribution verbs (*a déclaré, selon, estime…*) instead of German |
| Event joins (PR #3) | Logic | French stop words and places; events become a minor input, topics are the main unit |
| Evidence labels, citation validator | As is | Nothing |
| HITL approval | As is | Used to approve shared facts per topic |
| Budgets, loop guards, kill switch | As is | Nothing |
| Web app | Shell | New topic page (from the demo), drop the German digest front page |
| Telegram digest | Keep for internal review | Not the product |

### French processing (decided 19 Dec 2026: French sources only, no translation)

The engine processes French text directly. Translation is not built: it would add cost and change the wording of the passages people check. Language-specific spots to switch to French, none of them large:

- `language` / `lang` defaults `"de"` → `"fr"` (`domain.py`, `db.py`)
- Claim attribution verbs in `claims.py` (*a déclaré, a affirmé, selon, estime, juge, d'après*)
- Stop words and place names in `events.py`
- Postgres full-text search `'german'` → `'french'` (`migrations/003_postgres.sql`, `search.py`)
- LLM prompts for claim extraction and stance: written in French, ask for French output
- French test fixtures, so the suite checks the French path

If any of these turns out costly, the fallback is to translate inside the engine only, and always show the original French passage.

### New, minimal data model

```
topics       id, slug, title, question
roots        id, topic_id, text, source_url, span, reported_by (count), status
positions    id, topic_id, summary          -- grouped by what is argued, not by who
speakers     id, name, kind, basis          -- candidate, think tank, union, columnist...; basis is written, disputable
claims       (existing table) + topic_id, position_id, speaker_id
links        claim_id, root_id, is_guess
forks        topic_id, root_id, left_claim_id, right_claim_id
```

## 7. Neutrality rules (stricter than for news)

1. **Same treatment for every position on every question**: same number of claim slots, same source standards. A position with nothing to say on a fact shows as an omission, not as missing.
2. **No scores, no rankings, no "who's right".**
3. **Every shared fact links to an official source.** Disputed figures are shown as disputed, with both sources.
4. **Approval is logged.** Who approved each shared fact, and when, is public on the page.
5. **Wording check.** Claim summaries use each position's own terms. Until launch, the project owner reviews every page alone; a second reviewer is added before public launch (decided 19 Dec 2026).
6. **A correction channel.** A visible way to flag an error, with fixes logged.

## 8. Deferred (lives on `research/tracing-engine` until needed)

- Video transcripts: start with **official debate transcripts only**, after v1.
- Social media, influence tracking, daily monitoring: out of scope.
- Reasoning-scheme labels, AIF export, prediction test (Test 1).
- Automatic root proposal at scale; for v1, roots are proposed by the engine from official sources and approved per topic.
- Test 2 (auditability with annotators) runs once, on v1 pages, before launch.

## 9. Timeline to the first round

| When | What |
|---|---|
| Late Dec – mid Jan | Hand-built demo topic (§4); test with 5–10 people |
| Mid Jan – Feb | French source registry; topic page in the web app; engine fills 6–8 topics from opinion pieces, think-tank notes and statements; human approval of facts |
| March | Ingest programmes as they're published, as more claims; neutrality review of every page |
| From 5 April | Official campaign: weekly refresh plus updates after debates |
| 18 April / 2 May | First round / second round; pages keep every position, whoever is still running |

## 10. Open decisions

- Which 6–8 topics? Choose the questions with the most argued opinion and the best official facts, not our guesses.
- How positions are grouped: by hand for the demo, then proposed by the engine (Key Point Analysis style) and approved.
- Who the second reviewer is, to be found before public launch (§7.5).
