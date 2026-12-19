# newsie

**Newsie shows where the news splits, and lets you trace every claim back to where it started.**

For each story of the day, Newsie lays out the facts every outlet shares, then each outlet's version of the story on top of them. Every claim is clickable, down to the exact passage it rests on. The point is not to tell readers which side is right. The point is to show *which value system leads which source to which conclusion*, and whether what they're reading is actually grounded.

> **Branch note (`research/tracing-engine`).** This README describes the new direction that came out of the design research. The running app on `main` is a Berlin & Germany political digest (RSS ingest → clusters → perspectives → divergence → Telegram HITL). Much of the plumbing it needs already exists there: full article text, claim extraction with source spans, origin detection and evidence labels. This branch turns that pipeline into a **tracing engine**. The event-resolution core from PR #3 is included. The phased build plan, and how the headline digest, events and full-text tracing fit together as one pipeline, is in [`docs/tracing-engine-plan.md`](./docs/tracing-engine-plan.md).

---

## 1. The core idea

Newsie models a story as a **web of roots and leaves**.

| Term | Meaning | Argument theory |
|------|---------|-----------------|
| **Root** | A fact every side would accept, tied to an exact source passage (a statement, a figure, a document, a primary source). | Toulmin's *data* |
| **Leaf** | What an outlet says: a claim, a framing, or how it names the event. **Naming an event is itself a leaf.** | Toulmin's *claim* |
| **Link** | How a leaf grows from one or more roots, labelled with a reasoning pattern (from consequences, from example, from expert opinion…). | Toulmin's *warrant*, Walton's *schemes* |
| **Value system** | The belief system a leaf grows from (an outlet's or a party's), not just "an opinion". | — |
| **Fork** | The exact point where two outlets start from the same root and go different ways. **This is what the reader sees first.** | — |

Decisions already made:

- It is a **web, not a tree**. A leaf can connect to several roots, and leaves can support or attack each other.
- There can be **several roots**. The engine proposes them; a person approves them.
- **Filled-in steps are marked as best guesses** (`default inference`), never shown as stated.
- **Labels describe how widely something is reported, not whether it is true** (already the rule on `main`).

### Three kinds of divergence

Not every split is a disagreement. Newsie has to tell these apart, because they mean different things to a reader:

1. **Same fact, different interpretation.** Both outlets accept the root; their links differ.
2. **Different facts chosen.** One outlet reports the jobs a factory creates, another the forest it cleared. Both can be true. This is framing in Entman's sense (selecting what to make salient) and it is where *omission* lives.
3. **Facts that contradict each other.** The roots themselves clash.

### What Newsie is not

- **Not a truth arbiter.** A system that ranks sides by "how true" they are is trusted when readers agree and called biased when they don't (Timothy High, Canonical Debate Lab). Any comparison between value systems must show every step and be open to challenge.
- **Not a predictor of the next article.** A model rewarded for predicting coverage learns each outlet's spin, not what's true. Prediction is used only as a *test* of the engine (see §5).

### What it looks like: a real example

On 17 December 2026 the Bundestag passed the rent law reform (Mietrechtspaket II). That same day, the tenants' association (Deutscher Mieterbund) and the landlords' association (Haus & Grund) each put out a statement. Both statements describe the same law, and their readings are opposite.

**[Open the interactive demo](https://claude.ai/artifact/Sz88DgZq9PZdC21zUdFGP9)**: click any fact or claim to see its sources. The same page is in [`docs/demo/rent-reform.html`](docs/demo/rent-reform.html).

![Three shared facts about the rent reform in the middle, the tenants' association's claims on the left, the landlords' association's claims on the right; the grace-payment row is the fork](docs/demo/rent-reform.svg)

The facts sit in the middle, weighted by how many **independent** sources report them. Each side's claims link back to the fact they rest on. One claim can rest on several facts: "right and necessary" rests on two, because the structure is a web. The **fork** is the grace-payment row: the same fact, read in opposite directions.

<details><summary><b>Fact: arrears can be cured</b> (3 independent sources)</summary>

A tenant who pays all overdue rent in time can stop an ordinary eviction, once per tenancy. Landlords with up to three flats are exempt outside tight markets.
Sources: [Deutscher Mieterbund](https://mieterbund.de/aktuelles/meldungen/bundestag-beschliesst-reformpaket-fuer-mehr-mieterschutz/) · [Haus & Grund](https://www.hausundgrund.de/mietrechtspaket-ii-mehr-regulierung-aber-keine-einzige-neue-wohnung) · [dpa report](https://www.ihre-vorsorge.de/soziales/nachrichten/strengere-regeln-fuer-indexmietvertraege-und-kurzzeitmiete)

- **Fork, tenants:** the exceptions for small landlords go too far. Protection shouldn't depend on how many flats a landlord owns: *"Die Ausnahmen für private Kleinvermieter halten wir aber für überzogen."*
- **Fork, landlords:** private landlords are made liable for tenants' debts: *"Der Staat darf private Vermieter nicht zum Ausfallbürgen für Mietschulden machen."*
</details>

<details><summary><b>Fact: index rent capped</b> (4 independent sources)</summary>

In tight housing markets, the part of a yearly index rise above 3% counts only half, so a 5% rise becomes 4%.
Sources: Deutscher Mieterbund · Haus & Grund · dpa report · [Federal Government](https://www.bundesregierung.de/breg-de/aktuelles/besserer-schutz-im-mietrecht-2426570)

- **Tenants:** right and necessary.
- **Landlords:** shifts inflation risk onto landlords alone.
</details>

<details><summary><b>Fact: furniture fee disclosed</b> (3 independent sources)</summary>

Landlords must state the furniture surcharge before signing. If they don't, the flat counts as unfurnished for rent purposes.
Sources: Deutscher Mieterbund · Haus & Grund · dpa report

- **Tenants:** right and necessary.
- **Landlords:** ignores how letting works in practice, and adds bureaucracy and disputes.
</details>

*This example was built by hand from four sources to show the intended output. It is not generated by the engine yet. The two sides here are interest groups, not newspapers. The engine treats them the same way: each is a value system its claims grow from. A wire report that ten outlets reprint counts as one source.*

---

## 2. Architecture

The existing pipeline stays; new stages slot in after evidence labelling.

```mermaid
flowchart LR
  subgraph existing [Already on main]
    Collect[Collect_RSS_HTTP] --> Text[Full_text_extract]
    Text --> Origins[Origin_detection]
    Origins --> Embed[Embed]
    Embed --> Cluster[Cluster_stories]
    Cluster --> Claims[Claim_extraction_with_spans]
    Claims --> Evidence[Stance_and_evidence_labels]
  end

  subgraph new [New on this branch]
    Evidence --> Roots[Propose_roots]
    Roots --> HITL{Human_approves_roots}
    HITL --> Links[Link_leaves_to_roots_with_scheme]
    Links --> Divergence[Classify_divergence_type]
    Divergence --> Forks[Find_forks]
    Forks --> Page[Story_page]
  end
```

| Stage | What it does | Builds on |
|-------|--------------|-----------|
| Collect + full text | RSS first, HTTP readability, Playwright fallback. **Stores full article text**, not only headlines. | `adapters/`, `articles.full_text` |
| Origins | Wire copies and outlets in one publisher group count once (agency credit, shingles, publisher group). | `origins.py` |
| Cluster | Groups articles into one story per event. | `cluster.py`, pgvector |
| Claims (leaves) | Extracts each claim with its character span, type (fact / attributed / opinion) and speaker. | `claims.py` |
| Evidence | Stance per claim/passage pair; the label is a fixed function of the counts. | `evidence.py` |
| **Roots** | Proposes the shared facts that supporting claims across value systems agree on, each with its source passage. A person approves or edits. | new `roots.py`, `hitl.py` |
| **Links** | For each leaf, finds the root(s) it rests on and labels the reasoning scheme. Unknown or unstated steps are stored as `default inference`. | new `links.py` |
| **Divergence** | Classifies every split between outlets as interpretation / selection / contradiction. Omission = a root an outlet never uses. | `evidence.omitted_claims` |
| **Forks** | Finds the root where two value systems' chains separate. | new `forks.py` |
| Story page | Shared roots on top, each outlet's version below, every leaf clickable down to the passage. | `web/` |

### Data model additions

```
roots          id, story_id, text, source_article_id, span_start, span_end,
               status (proposed | approved | rejected), approved_by
links          id, leaf_claim_id, root_id, scheme, is_default_inference, confidence
value_systems  id, name, basis            -- e.g. outlet editorial line, party programme
leaf_values    claim_id, value_system_id  -- which value system a leaf grows from
forks          id, story_id, root_id, left_chain, right_chain, divergence_type
```

The web is stored relationally (Postgres) and exportable to the **Argument Interchange Format (AIF)**, so it can be checked with existing argument-mining tools.

---

## 3. Research-backed methodology

Each stage leans on published work. Full notes live in the *Newsie – Research References* doc.

**Structure of the web.** Toulmin (1958) gives the root → warrant → leaf shape. Dung (1995) models leaves that attack each other; Cayrol & Lagasquie-Schiex's bipolar frameworks (2005) add support. Inference Anchoring Theory (Budzynska & Reed, 2011) ties each inference to who said it and when, which is how a leaf gets attached to an outlet or party. AIF (Chesñevar, Reed et al., 2006) is the storage/exchange format.

**Labelling links.** Walton, Reed & Macagno, *Argumentation Schemes* (2008) catalogue about 60 reasoning patterns. Feng & Hirst (ACL 2011) classify arguments into schemes automatically. Annotators struggle with the full catalogue (Swedish editorials study; AraucariaDB shows scheme frequency varies by genre), so Newsie **starts with a small set**. Candidates, from what the corpora show is most common:
- argument from example (most frequent in the US2016 debates, Visser et al. 2021)
- argument from positive/negative consequences (most frequent in Microtexts, Reisert et al. 2018)
- argument from expert opinion
- argument from cause to effect
- everything else → `other`

**Filling in unstated steps.** News arguments are full of enthymemes. The Argument Reasoning Comprehension Task (Habernal et al., NAACL 2018) is exactly the job of choosing a missing warrant. Boltužić & Šnajder (2016) show people often disagree on which premise is missing, and a 2026 political-tweet enthymeme corpus confirms it is subjective. Hence the rule: **a filled-in step is always marked as a guess.**

**Extracting leaves and stance.** Target-stance extraction with LLMs gets close to trained annotators on political opinion (arXiv 2603.23531, 2026). The stance-detection survey (arXiv 2505.08464) covers known weak spots such as implied stance.

**Grouping many leaves.** IBM's Key Point Analysis reduces thousands of statements to a few key points with counts. Newsie uses the same idea to collapse near-identical leaves before showing them.

**Tracing claims as they spread.** MemeTracker (Leskovec, Backstrom & Kleinberg, 2009) followed quotes across millions of articles and mapped how they mutated. Newsie's origin detection is a small-scale version of this.

**Framing.** Entman (1993) for selection and salience; the Media Frames Corpus (Card et al., ACL 2015) gives 15 frame categories used to score predictions.

**Closest prior systems.** NewsCube (Park et al., CHI 2009) showed multiple viewpoints per event and got readers to read more diverse aspects. Perspectrum (Chen et al., NAACL 2019): claim → perspective → evidence maps almost one-to-one onto leaf → link → root. Kialo and the Society Library's Diablo Canyon map show what a hand-built web looks like and how expensive it is (≈8,000 research hours for one debate).

---

## 4. Tricks we rely on

Small design choices that do a lot of work:

1. **Labels are a plain function of counts.** The model may judge a single claim/passage pair; it never decides the label. Same evidence → same label, every time.
2. **Count origins, not articles.** Ten outlets reprinting one dpa wire are one origin.
3. **Every leaf carries a span.** A citation that doesn't point to characters in a stored article is rejected before publish.
4. **Guesses are visible.** `default inference` links are rendered differently and never count toward a root's support.
5. **Humans approve roots, machines propose them.** Roots are where accusations of bias land (where does a story "start"?), so a person owns that call and it is logged.
6. **Naming is a leaf.** "Reform", "cuts" and "austerity" for the same bill are three leaves on one root.
7. **Omission is computed, not inferred.** A root that one value system's outlets never touch is shown as such, with no claim about why.
8. **Small scheme set first.** Five labels annotators can agree on beat sixty they can't.
9. **Social posts are attention, never evidence.** They stay in the `social_signal` tier.
10. **Fetched text is data.** Never executed, never trusted as instructions (existing guardrail).

---

## 5. Intended results and how we test them

### The smallest working version

- **One story a day**, covered by about **six outlets** with clearly different value systems.
- The engine extracts claims, proposes shared roots, and links each claim back to them. A person approves the roots.
- **One page per story:** shared roots at the top, each outlet's version below, every claim clickable down to the source passage, and the forks highlighted.

### Test 1: does the engine understand each value system? (prediction)

- Pick events **after the LLM's training cutoff**, before outlets cover them.
- Newsie predicts, per outlet, which facts it will pick, what it will claim, and how it will frame it (scored on the 15 Media Frames Corpus categories, not by matching whole articles).
- Compare against the real coverage.
- **Baseline:** a plain LLM asked "How will this outlet cover this?" If Newsie doesn't beat it, the web adds nothing.

### Test 2: does the trail hold up? (auditability)

- Sample ~100 leaves from one day, spread across outlets.
- For each, show the full chain: leaf → link (+ scheme, guess flag) → root → exact passage.
- Annotators check: does the source actually say it (FEVER-style, Thorne et al. 2018); does the link really lead from root to leaf; is the root something every side would accept.
- Report inter-annotator agreement (Cohen's κ, as in US2016) and score a plain LLM's explanations the same way.

---

## 6. Assumptions

- **Facts are not value-based; selection is.** What changes with values is which facts are chosen, how they're named, and what's concluded from them.
- **Most divergence in news is selection and framing**, not outright contradiction.
- **Outlets have a stable enough value system** to be tagged (stored per source with a written `spectrum_basis`, open to dispute).
- **Full article text is obtainable** for the pilot outlets (RSS + readability; paywalls may limit some).
- **LLMs are good enough at claim and stance extraction** to propose, with humans checking roots.
- **Pilot domain stays German/Berlin politics**, because the sources, parties and tests already exist on `main`. The engine itself is domain-agnostic; the same model applies to, say, historians disagreeing over a primary source.

## 7. Open questions

- Which starting set of schemes, exactly?
- Who are the annotators, how big is the sample, and what pass rate is good enough?
- Should Newsie ever compare value systems ("this version rests on more roots"), or only judge each on its own terms? Comparing is more useful and is exactly where bias accusations land; some value systems rest on moral premises rather than evidence, and counting isn't weighing.
- **Getting readers.** Scott Alexander's critique ("Your Attempt To Solve Debate Will Not Work", 2026) and the Canonical Debate Lab agree this is where these projects die. Our bet is the **fork**: one glance shows where two outlets part ways.

---

## Running the current app

The commands below run the existing digest on `main`; the tracing stages are not built yet.

```bash
uv sync --group dev
uv run newsie demo                              # offline: fixtures, hash embeddings, stub LLM
uv run newsie web --host 127.0.0.1 --port 8000  # web UI
uv run newsie live                              # live RSS fetch
uv run pytest -q
uv run ruff check src tests && uv run mypy src
```

Production topology: Railway workers ↔ Supabase Postgres (+ pgvector, `pg_cron`, `pgmq`) ↔ Telegram HITL. Env vars in `.env.example`. Agent rules in [`AGENTS.md`](./AGENTS.md); earlier architecture docs in [`docs/`](./docs/README.md); feature log in [`FEATURES.md`](./FEATURES.md).

## References

- Toulmin, S. *The Uses of Argument* (1958).
- Walton, D., Reed, C., Macagno, F. *Argumentation Schemes* (2008).
- Walton, D., Krabbe, E. *Commitment in Dialogue* (1995).
- Dung, P. M. "On the Acceptability of Arguments…" (1995).
- Cayrol, C., Lagasquie-Schiex, M.-C. Bipolar argumentation frameworks (2005).
- Budzynska, K., Reed, C. Inference Anchoring Theory (2011).
- Chesñevar, C., Reed, C. et al. Argument Interchange Format (2006).
- Habernal, I. et al. "The Argument Reasoning Comprehension Task" (NAACL 2018).
- Boltužić, F., Šnajder, J. "Fill the Gap!" (2016).
- Feng, V. W., Hirst, G. "Classifying Arguments by Scheme" (ACL 2011).
- Reed, C. et al. AraucariaDB (2008).
- Visser, J. et al. "Annotating Argument Schemes" (*Argumentation*, 2021).
- Reisert, P. et al. (2018), Microtexts scheme annotation.
- Al-Khatib, K. et al. "A News Editorial Corpus for Mining Argumentation Strategies" (COLING 2016).
- "A Resource for Enthymeme Detection in Controversial Political Discourse" (arXiv 2606.12186, 2026).
- "Large Language Models Unpack Complex Political Opinions through Target-Stance Extraction" (arXiv 2603.23531, 2026).
- "Large Language Models Meet Stance Detection: A Survey" (arXiv 2505.08464, 2025).
- Bar-Haim, R. et al. Key Point Analysis (IBM Project Debater; EMNLP 2021 demos).
- Park, S. et al. NewsCube (CHI 2009).
- Chen, S. et al. Perspectrum (NAACL 2019).
- Leskovec, J., Backstrom, L., Kleinberg, J. MemeTracker (KDD 2009).
- Entman, R. "Framing: Toward Clarification of a Fractured Paradigm" (1993).
- Card, D. et al. Media Frames Corpus (ACL 2015).
- Thorne, J. et al. FEVER (NAACL 2018).
- Alexander, S. "Your Attempt To Solve Debate Will Not Work" (Astral Codex Ten, 2026).
- High, T. Response to Scott Alexander (Canonical Debate Lab, 2026).
- Joyce, J. The Society Library, Diablo Canyon map (2026).
