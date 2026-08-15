"""
graph_builder.py — loads the enterprise dependency network from SQLite into
an in-memory networkx DiGraph.

Node ids are namespaced strings: "initiative:<id>" or "technology:<id>" so
initiatives and technologies can share one graph without id collisions.
An edge A -> B means "A depends on B" (B must be ready before A).
"""

import networkx as nx
from db import get_conn


def node_key(node_type, node_id):
    return f"{node_type}:{node_id}"


def build_graph(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = get_conn()

    g = nx.DiGraph()

    for row in conn.execute("SELECT * FROM initiatives"):
        g.add_node(node_key("initiative", row["id"]), type="initiative", label=row["name"], data=dict(row))

    for row in conn.execute("SELECT * FROM technologies"):
        g.add_node(node_key("technology", row["id"]), type="technology", label=row["name"], data=dict(row))

    for row in conn.execute("SELECT * FROM dependencies"):
        src = node_key(row["source_type"], row["source_id"])
        tgt = node_key(row["target_type"], row["target_id"])
        if src in g and tgt in g:
            g.add_edge(src, tgt,
                       dependency_type=row["dependency_type"],
                       criticality=row["criticality"],
                       reason=row["reason"])

    if own_conn:
        conn.close()
    return g


def initiative_team_allocations(conn=None):
    """Returns { team_id: [(initiative_id, initiative_name, allocation, start, end, status), ...] }"""
    own_conn = conn is None
    if own_conn:
        conn = get_conn()

    result = {}
    rows = conn.execute("""
        SELECT it.team_id, it.allocation, i.id as initiative_id, i.name as initiative_name,
               i.start_date, i.end_date, i.status
        FROM initiative_teams it
        JOIN initiatives i ON i.id = it.initiative_id
    """).fetchall()
    for r in rows:
        result.setdefault(r["team_id"], []).append({
            "initiative_id": r["initiative_id"],
            "initiative_name": r["initiative_name"],
            "allocation": r["allocation"],
            "start_date": r["start_date"],
            "end_date": r["end_date"],
            "status": r["status"],
        })
    if own_conn:
        conn.close()
    return result
