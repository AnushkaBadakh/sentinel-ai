# Database Design

SQLite file: `backend/sentinel.db` (auto-created + seeded on first run via
`backend/db.py::init_db()` / `backend/seed_data.py::seed_all()`).

```
teams
-----
id | name | specialisation | capacity

technologies
------------
id | name | category | description

initiatives
-----------
id | name | description | owner | status | priority | start_date | end_date
   | budget | business_criticality | is_synthetic_new | created_at

dependencies                              (generic edge table)
------------
id | source_type | source_id | target_type | target_id
   | dependency_type (technical|data|process|team|resource|timeline)
   | criticality (1-5) | reason | created_by | created_at

initiative_teams                          (resource allocation)
-----------------
id | initiative_id | team_id | allocation (% of team capacity)

initiative_technologies                   (requires / produces)
------------------------
id | initiative_id | technology_id | relationship

recommendations                           (AI analysis audit trail)
----------------
id | initiative_id | initiative_name | risk_score | risk_level
   | reasoning | payload_json | created_at

audit_logs
----------
id | user_name | action | entity | details | timestamp
```

## Design notes

- **`dependencies` is a single polymorphic edge table** (`source_type`/
  `target_type` + id) rather than separate `initiative_dependencies` and
  `initiative_technology_dependencies` tables. This lets the graph builder
  (`engine/graph_builder.py`) load the whole enterprise network — both
  initiative→initiative and initiative→technology edges — with one query,
  and is exactly the shape FR-04 asks for (`source, relationship, target,
  strength, reason, created_by, created_at`).
- **`initiative_teams.allocation`** is a percentage of that team's total
  capacity consumed by the initiative for its duration. Summing allocation
  across all *concurrently active* initiatives per team is how
  `conflict_engine.resource_conflicts()` detects over-allocation (FR-06,
  FR-11).
- **Every AI recommendation is persisted** to `recommendations`
  (`payload_json` holds the full structured evidence, not just the prose
  explanation) so that a "surprise record" analysis is reproducible and
  auditable after the fact — satisfying the brief's traceability and
  auditability requirements (PRD sections 14, 23, 25).
- **`is_synthetic_new`** flags initiatives that originated from the dynamic
  "Analyse New Initiative" flow (as opposed to the seeded portfolio or a
  manually-created one), so the UI/API can distinguish "this was inferred
  live" from "this was always in the dataset."
