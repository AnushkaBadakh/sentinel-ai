"""
bottleneck_engine.py — FR-12 Bottleneck Detection.

A node (initiative or technology) is a transformation bottleneck if many
other initiatives depend on it, directly or indirectly. We use in-degree
(direct dependents) plus a networkx betweenness-centrality pass (indirect
"pinch point" effect) to rank bottlenecks.
"""

import networkx as nx

BOTTLENECK_MIN_DEPENDENTS = 3


def detect_bottlenecks(g):
    centrality = nx.betweenness_centrality(g) if g.number_of_nodes() > 2 else {n: 0 for n in g.nodes}

    bottlenecks = []
    for n in g.nodes:
        dependents = list(g.predecessors(n))  # nodes that depend ON n
        if len(dependents) >= BOTTLENECK_MIN_DEPENDENTS:
            bottlenecks.append({
                "node": n,
                "label": g.nodes[n]["label"],
                "type": g.nodes[n]["type"],
                "dependent_count": len(dependents),
                "dependents": [g.nodes[d]["label"] for d in dependents],
                "centrality_score": round(centrality.get(n, 0), 3),
            })
    bottlenecks.sort(key=lambda b: (b["dependent_count"], b["centrality_score"]), reverse=True)
    return bottlenecks
