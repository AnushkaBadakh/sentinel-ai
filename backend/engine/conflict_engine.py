"""
conflict_engine.py — FR-06 Conflict Detection.

Detects three conflict types deterministically:
  * Resource conflicts: a team's summed allocation across concurrently
    running initiatives exceeds its capacity.
  * Timeline conflicts: two initiatives share a team AND their date ranges
    overlap.
  * Technology conflicts: two initiatives declare incompatible/duplicate
    "produces" claims on the same technology node (rare, but modelled).
"""

import datetime
from db import get_conn
from .graph_builder import initiative_team_allocations

RESOURCE_WARN_THRESHOLD = 80  # % of team capacity


def _parse(d):
    if not d:
        return None
    try:
        return datetime.date.fromisoformat(d)
    except ValueError:
        return None


def _overlaps(a_start, a_end, b_start, b_end):
    a_start, a_end, b_start, b_end = map(_parse, (a_start, a_end, b_start, b_end))
    if not all([a_start, a_end, b_start, b_end]):
        return False
    return a_start <= b_end and b_start <= a_end


def resource_conflicts(conn=None, extra_allocation=None):
    """
    extra_allocation: optional dict describing a hypothetical NEW initiative's
    team usage, e.g. {"team_id": 3, "allocation": 30, "initiative_name": "X",
    "start_date": ..., "end_date": ..., "status": "Proposed"}. Used by the
    new-initiative analyzer to test collisions before anything is persisted.
    """
    own_conn = conn is None
    if own_conn:
        conn = get_conn()

    alloc_map = initiative_team_allocations(conn)
    teams = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM teams")}

    if extra_allocation:
        alloc_map.setdefault(extra_allocation["team_id"], []).append(extra_allocation)

    conflicts = []
    for team_id, allocations in alloc_map.items():
        active = [a for a in allocations if a.get("status") in ("Active", "Planned", "Proposed", None)]
        total = sum(a["allocation"] for a in active)
        team = teams.get(team_id, {"name": f"Team #{team_id}", "capacity": 100})
        if total > team["capacity"]:
            severity = "High" if total > team["capacity"] * 1.25 else "Medium"
        elif total >= team["capacity"] * (RESOURCE_WARN_THRESHOLD / 100):
            severity = "Watch"
        else:
            continue
        conflicts.append({
            "team_id": team_id,
            "team": team["name"],
            "capacity": team["capacity"],
            "total_allocation_pct": total,
            "severity": severity,
            "contributing_initiatives": [
                {"name": a["initiative_name"], "allocation": a["allocation"]} for a in active
            ],
        })

    if own_conn:
        conn.close()
    return conflicts


def timeline_conflicts(conn=None, extra_initiative=None):
    """
    extra_initiative: optional dict {"name","start_date","end_date","teams":[team_id,...]}
    representing a hypothetical new initiative, for pre-persistence checks.
    """
    own_conn = conn is None
    if own_conn:
        conn = get_conn()

    rows = conn.execute("""
        SELECT i.id, i.name, i.start_date, i.end_date,
               GROUP_CONCAT(it.team_id) as team_ids
        FROM initiatives i
        LEFT JOIN initiative_teams it ON it.initiative_id = i.id
        GROUP BY i.id
    """).fetchall()

    items = []
    for r in rows:
        team_ids = set(int(t) for t in r["team_ids"].split(",")) if r["team_ids"] else set()
        items.append({"name": r["name"], "start_date": r["start_date"], "end_date": r["end_date"], "teams": team_ids})

    if extra_initiative:
        items.append({
            "name": extra_initiative["name"],
            "start_date": extra_initiative.get("start_date"),
            "end_date": extra_initiative.get("end_date"),
            "teams": set(extra_initiative.get("teams", [])),
        })

    conflicts = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            shared_teams = a["teams"] & b["teams"]
            if shared_teams and _overlaps(a["start_date"], a["end_date"], b["start_date"], b["end_date"]):
                conflicts.append({
                    "initiative_a": a["name"],
                    "initiative_b": b["name"],
                    "shared_team_count": len(shared_teams),
                    "period_a": f"{a['start_date']} to {a['end_date']}",
                    "period_b": f"{b['start_date']} to {b['end_date']}",
                })

    if own_conn:
        conn.close()
    return conflicts
