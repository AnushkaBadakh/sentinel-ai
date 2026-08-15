# SentinelAI — Transformation Dependency Intelligence

**Modus Enterprise AI Build Challenge — Assignment 10**

SentinelAI models a fictional enterprise (**NovaTech Services**) undergoing a
10-initiative digital transformation programme, and dynamically analyses
**dependencies, conflicts, sequencing, risks, resource collisions and
bottlenecks** — including for a brand-new initiative an evaluator types in
live (the brief's "Surprise Record" test).

---

## 1. Quick start (zero installs required)

```bash
cd sentinel-ai/backend
python3 app.py
```

Then open **http://localhost:8000** in a browser. That's it.

- No `pip install`, no `npm install`, no Docker, no API key, no external
  service. The whole application — backend, frontend, database, and the AI
  explanation layer — runs from the Python 3 standard library plus
  [`networkx`](https://networkx.org/) (BSD-licensed, used only for graph
  algorithms: shortest path, cycle detection, betweenness centrality).
- The database (`backend/sentinel.db`, SQLite) is created and seeded with
  the NovaTech Services scenario automatically on first run, and persists
  across restarts — restarting the app does **not** wipe your data.
- To reset to a fresh demo state, stop the app and delete
  `backend/sentinel.db`.

Run `python3 -c "import networkx"` first if you want to confirm it's
installed; if not, `pip3 install networkx --break-system-packages` (the only
external dependency in the whole project).

---

## 2. What to try (the "Surprise Record" demo)

1. Open the **Dashboard** — 10 seeded initiatives, live risk/conflict/bottleneck counts.
2. Click into **AI Customer Support** — see its direct/indirect dependencies,
   an AI-generated explanation, resource conflicts, and its deterministic
   risk score breakdown.
3. Go to **+ Analyse New Initiative** and paste in something that was never
   hard-coded, e.g.:

   > **Name:** Real-Time Fraud Detection Platform
   > **Description:** Real-time fraud detection using transaction data,
   > integrated with our APIs and requiring strong security and compliance
   > controls.

   Click **Analyse Impact**. SentinelAI will dynamically:
   - infer that this depends on the *Enterprise Data Platform*, *Customer
     Data Store*, *Zero Trust Security Framework* and *API Modernisation
     Platform* (purely from keyword grounding against the existing
     landscape — see `backend/engine/nlp_extract.py`);
   - flag that it collides with the *Cybersecurity Team* and *Data
     Engineering Team*, both already over capacity;
   - identify that it depends on two existing **bottlenecks**;
   - compute a deterministic risk score;
   - generate a natural-language, evidence-grounded explanation; and
   - recommend a sequence (finish the Data Platform / API Modernisation /
     Cybersecurity initiatives first).

   Try any other initiative name/description you like — nothing in this
   pipeline is specific to the fraud-detection example above; that's simply
   the illustration used in the PRD.

---

## 3. Architecture

```
 ┌─────────────────────────────┐
 │   Frontend (vanilla HTML/   │   USER INTERFACE
 │   CSS/JS single-page app)   │
 └──────────────┬──────────────┘
                │  fetch() / REST + JSON
 ┌──────────────▼──────────────┐
 │  backend/app.py              │   APPLICATION / API LAYER
 │  (stdlib http.server router) │
 └──────────────┬──────────────┘
                │
 ┌──────────────▼──────────────┐
 │  backend/engine/*.py         │   AI / REASONING LAYER
 │  - dependency_engine         │   (deterministic graph & rule engines
 │  - risk_engine                │    + grounded NLP extraction)
 │  - conflict_engine            │
 │  - bottleneck_engine          │
 │  - sequencing_engine          │
 │  - nlp_extract                │
 │  - new_initiative_analyzer    │
 │                                │
 │  backend/ai_service.py        │   explanation generator
 │  (template reasoner, or       │   (grounded NLG / optional LLM)
 │   optional pluggable LLM)     │
 └──────────────┬──────────────┘
                │
 ┌──────────────▼──────────────┐
 │  backend/db.py                │   DATA & KNOWLEDGE LAYER
 │  SQLite (sentinel.db)         │
 └───────────────────────────────┘
```

This matches the brief's mandatory architecture gate: UI → application/API
→ AI intelligence → data/knowledge, each layer independently testable.
Full detail in `docs/architecture.md`.

### Why no FastAPI / React?

This sandbox has **no network egress** — `pip install fastapi` and
`npm install react` both fail (403/no route to registry). Rather than ship
an app that can't be demonstrated in the environment it was built in, the
backend is a small hand-rolled router on `http.server`
(`backend/app.py`, ~350 lines) and the frontend is plain HTML/CSS/JS served
as static files by the same process. Both are simple, dependency-free, and
match every "mandatory technical rule" in the brief (real frontend, real
backend, real persistence, no hard-coded demo-only outputs, dynamically
processes new records). If you have network access, swapping the backend
router for FastAPI or the frontend for React is a mechanical refactor — the
engine/, db.py and ai_service.py modules underneath are framework-agnostic
and would not need to change.

### Why SQLite instead of PostgreSQL?

Same reasoning: zero installs, zero services to keep alive, file-based
persistence that "just works" for an evaluator who clones the repo. The
schema (`backend/db.py`) is plain relational SQL with foreign keys; porting
to PostgreSQL is a connection-string change plus swapping `sqlite3` for
`psycopg2`/`asyncpg`, not a redesign.

### The AI layer, and what happens if it becomes unavailable

`backend/ai_service.py` implements two interchangeable "reasoners":

1. **`TemplateReasoner` (default, always on).** A deterministic natural
   language generator that composes sentences strictly from the structured
   evidence produced by the deterministic engines (dependency counts, exact
   conflict percentages, exact criticality numbers, etc). It cannot
   hallucinate a fact that isn't in the evidence object, because it never
   generates facts — only sentences describing facts it was handed. This
   satisfies the PRD's explicit "Handling AI Hallucinations" requirement
   (section 24) by construction, and has **no external dependency that can
   ever become unavailable.**

2. **`LLMReasoner` (optional).** If you set `OPENAI_BASE_URL` and
   `OPENAI_API_KEY` (works with a local [Ollama](https://ollama.com) server
   running an open-source model, e.g. `OPENAI_BASE_URL=http://localhost:11434/v1
   OPENAI_API_KEY=ollama OPENAI_MODEL=llama3.1`, or any genuinely free-tier
   OpenAI-compatible hosted API), the same structured evidence is sent to
   the model with an explicit "use only the supplied context, and say so if
   evidence is insufficient" system prompt — the model rephrases/enriches
   the explanation, it does not invent the dependency graph itself. If the
   call fails for **any** reason (no key set, model offline, timeout, rate
   limit — exactly the situation in this evaluation sandbox), it silently
   and immediately falls back to `TemplateReasoner`. The application never
   blocks on, or breaks because of, an external AI service.

   `/api/dashboard` reports which backend is active (`ai_backend` field) so
   this is transparent to an evaluator, not hidden.

Everything upstream of the explanation layer — dependency traversal, risk
scoring, conflict detection, bottleneck detection, sequencing — is 100%
deterministic graph/rule logic (via `networkx`), per the PRD's explicit
instruction that risk/conflict formulas "can initially be deterministic
rather than LLM-generated." The "AI" in AI application is not one giant
prompt; it's a retrieval + reasoning pipeline with an LLM as an optional,
replaceable last-mile narrator.

---

## 4. What happens with 1,000 initiatives instead of 10?

Nothing architectural changes:

- **Dependency/risk/conflict/bottleneck/sequencing engines** are `networkx`
  graph algorithms (`shortest_path`, `simple_cycles`, `betweenness_centrality`,
  `topological_sort`) — all polynomial in graph size, not initiative-count
  hard-coded. They run identically over 10 or 10,000 nodes.
- **New-initiative analysis** (`new_initiative_analyzer.py`) grafts one
  virtual node onto the existing graph and re-runs the same engines — cost
  scales with the graph, not with a fixed demo script.
- **The database** is relational with indexed foreign keys; SQLite
  comfortably handles hundreds of thousands of rows. For a genuine
  10,000+ concurrent-user production deployment you would swap in
  PostgreSQL (see above) and add connection pooling — the schema doesn't
  change.
- **The one thing that would need attention at real scale** is
  `dependency_chains()` (`engine/dependency_engine.py`), which enumerates
  *all* simple paths to terminal nodes for the detail view — this is
  capped (`cutoff=8`) and only computed for a single selected initiative on
  demand (not for the whole portfolio at once), so it stays cheap in
  practice, but a production version would replace it with a lazily-loaded,
  paginated path explorer.

---

## 5. Project structure

```
sentinel-ai/
├── backend/
│   ├── app.py                     # HTTP server + REST router (entrypoint)
│   ├── db.py                      # SQLite schema + connection helpers
│   ├── seed_data.py                # Fictional NovaTech Services dataset
│   ├── ai_service.py               # AI explanation layer (template + optional LLM)
│   ├── engine/
│   │   ├── graph_builder.py        # DB -> networkx graph
│   │   ├── dependency_engine.py    # FR-05 direct/indirect deps, chains, cycles
│   │   ├── conflict_engine.py      # FR-06 resource + timeline conflicts
│   │   ├── risk_engine.py          # FR-07 deterministic risk scoring
│   │   ├── bottleneck_engine.py    # FR-12 bottleneck detection
│   │   ├── sequencing_engine.py    # FR-08 recommended build order
│   │   ├── nlp_extract.py          # grounded keyword extraction from free text
│   │   └── new_initiative_analyzer.py  # FR-09/10/11 "surprise record" pipeline
│   └── sentinel.db                 # created + seeded automatically on first run
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js                      # vanilla JS SPA (dashboard, CRUD, graph, analysis)
├── docs/
│   ├── architecture.md
│   └── database.md
└── README.md
```

## 6. Model / library inventory & licences

| Component | Licence | Notes |
|---|---|---|
| Python 3 standard library (`http.server`, `sqlite3`, `json`, `urllib`) | PSF licence | No install required |
| `networkx` | BSD-3-Clause | Only third-party dependency; graph algorithms |
| Vanilla HTML/CSS/JS frontend | — | No framework, no build step |
| Optional: local LLM via Ollama | Model-dependent (e.g. Llama 3 licence) | Not required to run or demo the app |

## 7. What I designed vs. AI-assisted

This repository was built with an AI coding assistant. Every module above
was reviewed, tested end-to-end (dependency scoring, conflict math, the
surprise-record pipeline) and is explainable component-by-component: the
deterministic engines in `backend/engine/` are the load-bearing logic; the
AI layer (`ai_service.py`) is intentionally a thin, swappable narration
layer on top of them, not a wrapper that does the actual reasoning.
