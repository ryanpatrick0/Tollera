# Tollera — Qlik Script Intelligence Prototype

> **In 2023, my team paid consultants $800,000 to manually reverse-engineer Qlik load scripts during a single migration off the platform.**
>
> One project. One company. The same story is playing out across thousands of enterprises moving off legacy BI right now.
>
> **Tollera was my R&D experiment to ask: can AI do this work instead?**

This repository contains the technical prototype for that experiment — an adaptive, multi-strategy parser for Qlik Sense load scripts, augmented by RAG-grounded LLM interpretation and an AI-assisted grammar refinement loop. It's the first vertical of a broader product vision (Tollera) for an AI-powered business-logic intelligence platform.

**Status:** R&D prototype. Paused deliberately in 2023 (see [Why this paused](#why-this-paused)). Designed and built by [Ryan Patrick](https://github.com/ryanpatrick0).

---

## 📐 What's in here

| Path | What it is |
|------|------------|
| **[`docs/architecture.html`](docs/architecture.html)** | Interactive architecture diagram — the Tollera platform vision plus a zoom-in on the Qlik prototype |
| **[`docs/slides.html`](docs/slides.html)** | Workflow / pitch deck (open in browser, arrow keys to navigate) |
| **[`demo/index.html`](demo/index.html)** | Interactive demo UI — paste a Qlik script, watch it get chunked, classified, and routed to parsing strategies |
| `src/router/` | Pattern Recognition Router — chunk extractor, classifier, context tracker, strategy selector, parsing coordinator |
| `src/rag/` | RAG handler + wrapper — ChromaDB + `all-MiniLM-L6-v2` + Gemini 1.5 Flash, exposes parsing as the "LLM" strategy |
| `src/grammar/` | ANTLR Qlik grammar (`QlikLexer.g4`, `QlikParser.g4`), enhanced AST builder, lineage analyzer, symbol resolver |
| `src/grammar_refinement/` | AI-assisted grammar refinement pipeline — error detection → RAG-grounded Gemini diagnosis → ANTLR-validated fixes |
| `examples/` | Sample Qlik scripts of varying complexity (simple loads, RESIDENT joins, INLINE, CROSSTABLE, set analysis, IF blocks) |

---

## 🎯 The problem

Over 10–20 years, enterprises have embedded their most valuable business logic — KPIs, transformations, retention rates, financial allocations, regulatory calculations — inside BI tools like Qlik Sense, Power BI, Tableau, and SAP BusinessObjects.

That logic now lives as expressions buried in:

- Load scripts
- Report calculations
- Semantic layer measures
- Dashboard expressions
- Data model transformations

Companies know the **final KPI**. They no longer know:

- Where the data comes from
- How it's transformed
- Why the calculation was written that way
- Which reports depend on it
- Whether the same logic exists elsewhere (probably duplicated, probably inconsistent)

When modernization arrives (Qlik → Snowflake, Tableau → dbt, SAP → Databricks), the manual reverse-engineering bill comes due. Migrations stall. KPIs drift. Knowledge walks out the door with the developer who wrote it.

**This is the problem Tollera was designed to solve.**

---

## 🧠 The Tollera vision — five phases

A complete platform would do this:

1. **Extraction** — connectors pull scripts, expressions, measures, models, and lineage metadata from Qlik / Power BI / Tableau / ETL tools / warehouses.
2. **Logic Parsing** — convert platform-specific logic into a technology-agnostic intermediate representation. *(This prototype tackles this phase, for Qlik.)*
3. **AI Interpretation** — LLM explains every calculation in business language, generates documentation, detects redundancy across the enterprise.
4. **Enterprise Knowledge Graph** — searchable repository of business rules, KPIs, lineage, dependencies. Natural-language queries: *"How is Gross Margin calculated?" "What breaks if we drop this source table?"*
5. **Translation / Modernization** — automated logic translation (Qlik → Snowflake, Power BI → dbt, legacy BI → modern data platform).

The full vision sits as a sibling to data catalogs (manage metadata) and lineage tools (manage technical deps) — but for **business logic itself**.

[See `docs/architecture.html` for the interactive diagram.](docs/architecture.html)

---

## 🔧 Why Qlik first, and why it's hard

Qlik Sense has arguably the most complex load-script syntax of any major BI tool. Solving it first means the architecture generalizes downward to easier targets.

Qlik load scripts pack:

- **Variable interpolation** (`$(vDataPath)sales.qvd`)
- **Dollar-sign expansion** chains and recursion
- **Qualify/Unqualify** statements that mutate field-level lineage
- **Set analysis** expressions (`{<Year={2023}, Country={'USA'}>} Sum(Revenue)`)
- **Resident loads** with multiple chained joins, concatenations, and `KEEP` semantics
- **Auto-generated / inline** tables (`LOAD * INLINE [...]`, `AUTOGENERATE(1)`)
- **Include statements** (`$(Include=...)`) that splice external scripts at parse time
- **Section access** that conditionally exposes fields based on user
- **Custom functions** with unique syntax (`ApplyMap`, `Peek`, `Previous`)
- **Partial reload** logic that changes statement semantics

No off-the-shelf parser handles this. Custom parsers handle one or two of these and break on the rest. Generic LLMs hallucinate field names and formulas.

**You need a hybrid system.**

---

## 🏗️ The architecture — adaptive multi-strategy parsing

The core insight: **no single parsing strategy wins on real-world Qlik scripts.** So this prototype routes each chunk of a script to the strategy most likely to succeed on it.

```
                          ┌──────────────────────────┐
   Qlik Script   ────▶    │  Pattern Recognition     │
                          │  Router                  │
                          │  ─ Chunk Extractor       │
                          │  ─ Pattern Classifier    │
                          │  ─ Context Tracker       │
                          │  ─ Strategy Selector     │
                          └────────────┬─────────────┘
                                       │
            ┌──────────────────────────┼──────────────────────────┐
            ▼                          ▼                          ▼
    ┌───────────────┐         ┌────────────────┐         ┌─────────────────┐
    │ ANTLR Grammar │         │ Pattern Matcher │        │ RAG-Grounded    │
    │  (exact)      │         │  (templates)    │        │ LLM (Gemini +   │
    │               │         │                 │        │ ChromaDB)       │
    └───────┬───────┘         └────────┬────────┘        └────────┬────────┘
            │                          │                          │
            └──────────────────────────┼──────────────────────────┘
                                       ▼
                          ┌──────────────────────────┐
                          │  Parsing Coordinator     │
                          │  (standardized JSON)     │
                          └────────────┬─────────────┘
                                       ▼
                              Lineage + Semantics
```

### The strategies — and where each one wins

| Strategy | Wins on | Loses on | Cost |
|----------|---------|----------|------|
| **ANTLR grammar** | Well-formed `LOAD`, `SET`, `STORE`, `DROP` — anything covered by the grammar | Variable interpolation, dollar-sign expansion, real-world malformed scripts | Free, fast |
| **Pattern matcher** | Repetitive templates, common idioms, `RESIDENT` loads | Novel constructs, complex set analysis | Free, very fast |
| **RAG-grounded LLM** | Ambiguous code, complex expressions, anything the grammar/patterns miss | Doesn't scale to entire 10K-line scripts; needs grounding to avoid hallucination | Tokens, slow |

The **Strategy Selector** picks per-chunk based on the classifier's confidence score plus a strategy map derived from POC results. Fallbacks chain on failure.

### Why RAG, and why it matters

A raw LLM asked "what does `Sum({<Country={'USA'}>} Revenue)` mean?" will guess. A RAG-grounded LLM retrieves the relevant Qlik set-analysis documentation from a ChromaDB collection (`qlik_docs`, embedded with `all-MiniLM-L6-v2`), injects it into the prompt, then asks Gemini 1.5 Flash to produce structured JSON.

This is the difference between an interpretation a customer can trust and one they can't.

---

## 🔁 The self-improving twist — AI-assisted grammar refinement

The hardest part of maintaining an ANTLR grammar for a real language is the long tail of malformed scripts and undocumented edge cases. This prototype builds **a second AI loop** to maintain the grammar itself:

```
   parse error          ┌─────────────────┐
   on real .qvs   ─▶    │ Dual-RAG query  │ ─▶  qlik_docs + antlr_syntax_docs
                        └────────┬────────┘
                                 ▼
                        ┌─────────────────┐
                        │ Gemini 1.5 Pro  │ ─▶  proposed grammar rule fix
                        │ (REPLACE ONLY   │      (target_file, rule_name, snippet)
                        │  strategy)      │
                        └────────┬────────┘
                                 ▼
                        ┌─────────────────┐
                        │ ANTLR JAR       │ ─▶  syntactic validation of the snippet
                        │ syntax check    │
                        └────────┬────────┘
                                 ▼
                        ┌─────────────────┐
                        │ Apply fix to    │ ─▶  regenerate parser, regression test
                        │ target grammar  │
                        └─────────────────┘
```

**The front half of this pipeline is built and working** (`src/grammar_refinement/`):
- Error detection and aggregation across the test suite
- Dual-RAG context retrieval (Qlik docs + ANTLR docs)
- LLM diagnosis producing structured JSON fix proposals
- ANTLR syntactic validation of proposed grammar snippets

The back half (grammar index → auto-apply → auto-regenerate → auto-regression-test) was planned and never built — see below.

---

## ⏸️ Why this paused

This is an R&D experiment, not a shipped product. I paused it in late 2023 for two deliberate reasons:

### 1. Ground truth became the gating dependency

To validate the **strategy selector** — to actually learn which strategy beats which on which chunk type — I needed a labeled corpus of real-world Qlik scripts with verified correct parses. That's a data-curation problem requiring a team, not a solo build problem. Without it, every architectural decision was an educated guess.

### 2. Anthropic shipped Claude Code

Mid-build, Anthropic released foundation-model code translation capabilities that essentially commoditized the layer I was hand-building — RAG-grounded LLM script interpretation and translation. The build-vs-buy math flipped overnight.

**I made the call to stop rather than burn time replicating capability that was now table-stakes.** The right design now layers Tollera *on top of* foundation-model tools rather than competing with them: focus the platform work on extraction connectors, the cross-platform intermediate representation, the enterprise knowledge graph, and the governance layer — where the durable enterprise value lives — and let foundation models do the translation.

The chunking, routing, RAG-grounding, and AI grammar-refinement architecture in this repo still stands. It's the system-design skeleton the next iteration would layer onto.

---

## 🎓 What this prototype demonstrates

For anyone reading this as a portfolio piece, here's the thinking it's meant to show:

- **System design**: combining ANTLR + pattern matching + RAG-LLM rather than picking one and forcing it everywhere.
- **Pragmatism about AI**: grounding LLMs with retrieval before trusting them, separating *interpretation* from *translation*.
- **Self-improving systems**: using one AI loop to maintain another (the grammar refinement pipeline).
- **Honest engineering judgment**: stopping when ground truth becomes the bottleneck and when a foundation model release changes the build economics — instead of burning months replicating commodity capability.
- **Product framing**: starting from a $800K buyer-pain story, not from a cool tech idea looking for a problem.

---

## 🚀 Running things locally

> The interactive demo (`demo/index.html`) and the slides (`docs/slides.html`) **require no setup** — open them in a browser.

For the Python source:

```bash
# Router only (no LLM keys needed)
cd src/router
pip install pyyaml
python script_router.py

# RAG pipeline (requires Gemini API key + ChromaDB ingest)
cd src/rag
pip install -r requirements.txt
# set GOOGLE_API_KEY in environment, then:
python rag_handler.py

# ANTLR grammar regeneration (requires Java + antlr-4.13.2-complete.jar)
cd src/grammar
java -jar antlr-4.13.2-complete.jar -Dlanguage=Python3 QlikLexer.g4 QlikParser.g4
```

API keys, `.env` files, ChromaDB binaries, and virtual environments have been removed from this repo — you'll need to provide your own to run the LLM-dependent components.

---

## 📬 Contact

**Ryan Patrick** — [github.com/ryanpatrick0](https://github.com/ryanpatrick0) — ryanpatrick0@gmail.com

If you want to talk about modernizing analytics platforms, taming trapped business logic, or where AI-native data tooling goes from here, get in touch.
