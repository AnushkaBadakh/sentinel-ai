"""
dependency_engine.py — FR-05 Dependency Analysis.

Deterministic graph analysis (networkx) over the dependency network built by
graph_builder. No LLM involved here by design: dependency structure must be
exact and reproducible, not "reasoned" about probabilistically.
"""

import networkx as nx
from .graph_builder import node_key


def direct_dependencies(g, node):
    out = []
    for _, tgt, data in g.out_edges(node, data=True):
        out.append({
            "node": tgt,
            "label": g.nodes[tgt]["label"],
            "type": g.nodes[tgt]["type"],
            "dependency_type": data.get("dependency_type"),
            "criticality": data.get("criticality"),
            "reason": data.get("reason"),
        })
    return out


def indirect_dependencies(g, node, max_depth=6):
    """All nodes reachable by following depends_on edges, excluding direct deps, with path + hop distance."""
    direct = {e["node"] for e in direct_dependencies(g, node)}
    reachable = {}
    for target in g.nodes:
        if target == node or target in direct:
            continue
        try:
            path = nx.shortest_path(g, node, target)
        except nx.NetworkXNoPath:
            continue
        if len(path) - 1 <= max_depth and len(path) > 2:
            reachable[target] = {
                "node": target,
                "label": g.nodes[target]["label"],
                "type": g.nodes[target]["type"],
                "hops": len(path) - 1,
                "path": [g.nodes[n]["label"] for n in path],
            }
    return list(reachable.values())


def dependency_chains(g, node):
    """Every simple path from node to a terminal (no-outgoing-edge) node."""
    chains = []
    terminals = [n for n in g.nodes if g.out_degree(n) == 0 and n != node]
    for t in terminals:
        for path in nx.all_simple_paths(g, node, t, cutoff=8):
            chains.append([g.nodes[n]["label"] for n in path])
    return chains


def find_cycles(g):
    try:
        cycles = list(nx.simple_cycles(g))
    except Exception:
        cycles = []
    return [[g.nodes[n]["label"] for n in c] for c in cycles]


def critical_dependencies(g, node, threshold=4):
    return [d for d in direct_dependencies(g, node) if (d["criticality"] or 0) >= threshold]


def full_dependency_report(g, node):
    return {
        "direct": direct_dependencies(g, node),
        "indirect": indirect_dependencies(g, node),
        "chains": dependency_chains(g, node),
        "critical": critical_dependencies(g, node),
        "cycles_involving_node": [c for c in find_cycles(g) if g.nodes[node]["label"] in c],
    }
