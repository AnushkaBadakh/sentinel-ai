# Architecture

## Layered view (maps to the Modus "Mandatory Application Architecture" gate)

| Layer | Implementation | File(s) |
|---|---|---|
| User Interface | Vanilla JS single-page app, fetches JSON from the API layer | `frontend/index.html`, `app.js`, `style.css` |
| Application / API | Hand-rolled REST router on `http.server` | `backend/app.py` |
| AI Intelligence | Deterministic graph/rule engines + grounded NLP extraction + pluggable explanation generator | `backend/engine/*.py`, `backend/ai_service.py` |
| Data & Knowledge | SQLite, relational schema with foreign keys | `backend/db.py` |
| External research/data | Not required for Assignment 10 (no external research step in this assignment's FRs); the seeded NovaTech dataset stands in for "enterprise data" per the brief's instruction to invent a fictional programme | `backend/seed_data.py` |

## Request flow — existing initiative analysis

```
GET /api/initiatives/5/analysis
   -> app.py: analyse_initiative()
   -> graph_builder.build_graph()          (SQLite -> networkx DiGraph)
   -> risk_engine.score_initiative()
        -> dependency_engine.full_dependency_report()
        -> conflict_engine.resource_conflicts() / timeline_conflicts()
   -> ai_service.AI_SERVICE.explain_risk(evidence)
   -> JSON response (structured evidence + natural-language explanation)
```

## Request flow — new initiative / "Surprise Record"

```
POST /api/ai/analyse-initiative  { name, description, ... }
   -> new_initiative_analyzer.analyze_new_initiative()
        1. nlp_extract: ground free text against known technologies/teams
           (keyword match only -- every match cites the literal keyword
           that triggered it; nothing is invented)
        2. graph_builder.build_graph() + graft a virtual node "initiative:NEW"
           with edges into every matched technology
        3. impact analysis: which existing initiatives share those
           technologies (predecessors in the graph)
        4. conflict_engine.resource_conflicts(extra_allocation=...) with a
           hypothetical allocation for the new initiative -> resource collisions
        5. conflict_engine.timeline_conflicts(extra_initiative=...) -> timeline collisions
        6. bottleneck_engine.detect_bottlenecks() -> does the new initiative
           touch an existing bottleneck?
        7. deterministic risk score (same weighting as risk_engine)
        8. sequencing note: which existing "produces" initiatives should
           finish first
        9. ai_service.AI_SERVICE.explain_new_initiative(evidence)
   -> JSON response; if persist=true, also writes a real `initiatives` row
      (status="Proposed") plus dependency/team-allocation rows, so it
      becomes part of the live graph for subsequent queries
```

## Why the "surprise record" pipeline never hard-codes the demo example

`nlp_extract.py`'s keyword→technology/team map is generic transformation
vocabulary (data, API, security, cloud, ERP, analytics, workforce, ...),
not specific to any one initiative name. The fraud-detection example in the
PRD is one *possible* input; typing a completely different initiative
(e.g. "Supply Chain Visibility Platform" / "uses IoT sensor data and needs
the data platform and integration layer") produces a different, still
correctly-grounded result — try it.

## Data model

See `docs/database.md`.

## Handling growth (also see README §4)

- Graph algorithms used (`shortest_path`, `simple_cycles`,
  `betweenness_centrality`, `topological_sort`) are all standard `networkx`
  implementations with well-understood polynomial complexity in nodes +
  edges — they are not re-implemented per-initiative and don't hard-code
  the current portfolio size.
- The REST API is stateless per request (each handler opens its own SQLite
  connection); horizontal scaling of the API layer is possible without
  code changes once the DB is swapped for a networked one (PostgreSQL).
- The frontend fetches on demand per view; it does not load the entire
  portfolio into memory beyond what's rendered.

## Migration path to the originally-proposed stack

If network access is available in a future environment, the intended
production stack from the initial PRD draft remains a straightforward
migration:

- `backend/app.py`'s router → FastAPI (`APIRouter` + Pydantic schemas over
  the same handler functions — the engine/ modules underneath don't change).
- `db.py` (SQLite) → PostgreSQL via SQLAlchemy, same table/column names.
- `frontend/` (vanilla JS) → React + Vite, calling the same REST endpoints.
- `ai_service.LLMReasoner` → point `OPENAI_BASE_URL` at a real hosted
  free-tier model or local Ollama instance; no code change needed, just
  environment variables.
