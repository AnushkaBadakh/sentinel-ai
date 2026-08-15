"""
sequencing_engine.py — FR-08 Sequencing Recommendation.

Produces a recommended build order using topological sort over the
dependency graph restricted to initiative nodes, tie-broken by priority and
business criticality so that among independent initiatives, the more
important one is suggested first.
"""

import networkx as nx

PRIORITY_RANK = {"High": 0, "Medium": 1, "Low": 2}


def recommend_sequence(g, restrict_to_initiatives=True):
    if restrict_to_initiatives:
        sub_nodes = [n for n in g.nodes if g.nodes[n]["type"] == "initiative"]
    else:
        sub_nodes = list(g.nodes)

    # Build an initiative-only graph: A -> B collapsed through technology nodes.
    init_graph = nx.DiGraph()
    init_graph.add_nodes_from(sub_nodes)
    for n in sub_nodes:
        for reachable in nx.descendants(g, n):
            if reachable in sub_nodes:
                # n depends (transitively) on reachable => reachable must come first
                init_graph.add_edge(n, reachable)

    try:
        # reverse=True direction (dependency edges point to prerequisite); we want prerequisite first
        order = list(nx.topological_sort(reverse_view(init_graph)))
    except nx.NetworkXUnfeasible:
        order = list(init_graph.nodes)

    def sort_key(n):
        data = g.nodes[n]["data"]
        return (PRIORITY_RANK.get(data.get("priority"), 3), -(data.get("business_criticality") or 0))

    # Stable-sort respecting topological constraints: group into "levels" (no dependency between them)
    # then order each level by priority/criticality.
    levels = []
    remaining = init_graph.copy()
    while remaining.number_of_nodes() > 0:
        zero_out = [n for n in remaining.nodes if remaining.out_degree(n) == 0]
        if not zero_out:  # cycle fallback
            zero_out = list(remaining.nodes)
        zero_out.sort(key=sort_key)
        levels.append(zero_out)
        remaining.remove_nodes_from(zero_out)

    sequence = []
    for level in levels:
        for n in level:
            sequence.append({
                "node": n,
                "label": g.nodes[n]["label"],
                "priority": g.nodes[n]["data"].get("priority"),
                "business_criticality": g.nodes[n]["data"].get("business_criticality"),
            })
    return sequence


def reverse_view(dg):
    return dg.reverse(copy=False)
