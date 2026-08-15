"""
risk_engine.py — FR-07 Risk Analysis.

Deterministic 0-100 risk score (per the brief: "the exact formula can
initially be deterministic rather than LLM-generated"). Every factor that
contributes to the score is returned alongside the total, so the AI
explanation layer can quote exact numbers instead of inventing them.
"""

from db import get_conn
from .dependency_engine import full_dependency_report
from .conflict_engine import resource_conflicts, timeline_conflicts

WEIGHTS = {
    "dependency_count": 20,
    "max_criticality": 20,
    "resource_conflict": 20,
    "timeline_conflict": 15,
    "business_criticality": 15,
    "delayed_dependency": 10,
}


def _team_ids_for_initiative(conn, initiative_id):
    rows = conn.execute("SELECT team_id FROM initiative_teams WHERE initiative_id=?", (initiative_id,)).fetchall()
    return {r["team_id"] for r in rows}


def score_initiative(g, initiative_node, conn=None):
    own_conn = conn is None
    if own_conn:
        conn = get_conn()

    data = g.nodes[initiative_node]["data"]
    initiative_id = data["id"]

    dep_report = full_dependency_report(g, initiative_node)
    dep_count = len(dep_report["direct"]) + len(dep_report["indirect"])
    max_crit = max([d["criticality"] or 0 for d in dep_report["direct"]], default=0)

    team_ids = _team_ids_for_initiative(conn, initiative_id)
    res_conflicts = [c for c in resource_conflicts(conn) if c["team_id"] in team_ids]

    tl_conflicts = [c for c in timeline_conflicts(conn)
                     if c["initiative_a"] == data["name"] or c["initiative_b"] == data["name"]]

    # delayed dependency check: does any DIRECT initiative-type dependency have status Delayed?
    delayed = False
    for d in dep_report["direct"]:
        if d["type"] == "initiative":
            row = conn.execute("SELECT status FROM initiatives WHERE name=?", (d["label"],)).fetchone()
            if row and row["status"] == "Delayed":
                delayed = True

    factors = {
        "dependency_count": {
            "value": dep_count,
            "points": round(min(dep_count, 10) / 10 * WEIGHTS["dependency_count"], 1),
        },
        "max_criticality": {
            "value": max_crit,
            "points": round((max_crit / 5) * WEIGHTS["max_criticality"], 1) if max_crit else 0,
        },
        "resource_conflict": {
            "value": len(res_conflicts),
            "points": round(min(len(res_conflicts), 3) / 3 * WEIGHTS["resource_conflict"], 1),
        },
        "timeline_conflict": {
            "value": len(tl_conflicts),
            "points": round(min(len(tl_conflicts), 3) / 3 * WEIGHTS["timeline_conflict"], 1),
        },
        "business_criticality": {
            "value": data.get("business_criticality", 0),
            "points": round((data.get("business_criticality", 0) / 5) * WEIGHTS["business_criticality"], 1),
        },
        "delayed_dependency": {
            "value": delayed,
            "points": WEIGHTS["delayed_dependency"] if delayed else 0,
        },
    }

    total = round(sum(f["points"] for f in factors.values()))
    total = min(total, 100)
    level = "HIGH" if total >= 70 else "MEDIUM" if total >= 40 else "LOW"

    if own_conn:
        conn.close()

    return {
        "initiative": data["name"],
        "risk_score": total,
        "risk_level": level,
        "factors": factors,
        "dependency_report": dep_report,
        "resource_conflicts": res_conflicts,
        "timeline_conflicts": tl_conflicts,
    }
