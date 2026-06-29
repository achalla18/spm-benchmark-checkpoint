"""
SPMBench - Query Graph Generator + Experiment Runner
====================================================
The query graph is the small "pattern" that future algorithms search for
inside a database graph. This file builds on spmbench_database_graph.py.

Public API:
    generate_query_graph(database_graph, ...) -> (networkx.Graph, dict)
    run_generation_experiments(output_root="experiments") -> list of result dicts
"""

import os
import random
import warnings

import networkx as nx

import spmbench_database_graph as sp


# ---------------------------------------------------------------------------
# Part 1: Query graph generator
# ---------------------------------------------------------------------------
def generate_query_graph(
    database_graph,
    num_nodes=5,
    edge_distribution="mesh",
    unique_classes_mode="follow_database_distribution",
    target_matches=None,
):
    """
    Sample a small pattern graph from an existing database graph.

    unique_classes_mode:
        "follow_database_distribution" - uniform random sampling of nodes;
            class frequencies in the query inherit the database's distribution.
        "random" - pick distinct classes uniformly, then one node from each;
            every class is equally likely regardless of how common it is in the db.

    Returns (query_graph, metadata). Each query node keeps the original
    database id under the 'db_node_id' attribute for downstream verification.
    """
    # --- 1. Validate inputs ---
    if database_graph is None or database_graph.number_of_nodes() == 0:
        raise ValueError("database_graph is empty.")
    db_size = database_graph.number_of_nodes()
    if num_nodes > db_size:
        raise ValueError(
            f"Query num_nodes ({num_nodes}) > database size ({db_size})."
        )
    if num_nodes > db_size // 2:
        warnings.warn(
            "Query is large relative to the database; queries are usually much smaller."
        )

    # --- 2. target_matches: placeholder until controlled-match planting lands ---
    if target_matches is not None:
        # TODO: plant exactly `target_matches` copies of the query into the
        # database so algorithms have a ground-truth answer to find.
        warnings.warn(
            f"target_matches={target_matches} provided but not implemented yet; ignoring."
        )

    # --- 3. Sample database nodes per the chosen mode ---
    rng = random.Random(42)
    db_nodes = list(database_graph.nodes(data=True))

    if unique_classes_mode == "follow_database_distribution":
        # Uniform random sampling -> classes naturally follow db distribution.
        sampled = rng.sample(db_nodes, num_nodes)

    elif unique_classes_mode == "random":
        # Pick distinct classes uniformly, then one node from each.
        by_class = {}
        for n, d in db_nodes:
            by_class.setdefault(d.get("osm_class"), []).append((n, d))
        classes = sorted(by_class.keys())
        if num_nodes <= len(classes):
            chosen = rng.sample(classes, num_nodes)
        else:
            # Not enough distinct classes -> allow repeats.
            chosen = [rng.choice(classes) for _ in range(num_nodes)]
        sampled = [rng.choice(by_class[c]) for c in chosen]

    else:
        raise ValueError(f"Unknown unique_classes_mode: {unique_classes_mode}")

    # --- 4. Build the query graph; renumber ids 0..n-1, keep db_node_id ---
    Q = nx.Graph()
    for i, (db_id, attrs) in enumerate(sampled):
        Q.add_node(i, db_node_id=db_id, **attrs)

    # --- 5. Add edges using the same helpers as the database graph ---
    if edge_distribution == "mesh":
        # k=2 for tiny query graphs; clamp so we never ask for more neighbors
        # than we have other nodes.
        sp._connect_mesh(Q, k=min(2, num_nodes - 1))
    elif edge_distribution == "fully_connected":
        sp._connect_fully(Q)
    elif edge_distribution == "scale_free":
        sp._connect_scale_free(Q)
    else:
        raise ValueError(f"Unknown edge_distribution: {edge_distribution}")

    # --- 6. Metadata ---
    meta = {
        "query_nodes": Q.number_of_nodes(),
        "query_edges": Q.number_of_edges(),
        "edge_distribution": edge_distribution,
        "unique_classes_mode": unique_classes_mode,
        "target_matches": target_matches,  # echoed back, not yet implemented
        "query_classes": sorted({
            d.get("osm_class") for _, d in Q.nodes(data=True) if d.get("osm_class")
        }),
        "database_size": db_size,
    }
    return Q, meta


# ---------------------------------------------------------------------------
# Part 2: Experiment runner
# ---------------------------------------------------------------------------
LOCATIONS = [
    "Monrovia, Maryland",
    "Frederick, Maryland",
    "New York City, New York",
]
NODE_SIZES = [100, 500, 1000]
DISTRIBUTIONS = ["mesh", "scale_free", "fully_connected"]
EDGE_TYPES = ["metric", "topological", "directional"]

# Skip fully_connected above this size to avoid massive edge counts (n*(n-1)/2).
FULLY_CONNECTED_MAX = 200


def _slug(text):
    """Filesystem-friendly version of a place name."""
    return text.lower().replace(",", "").replace(" ", "_")


def run_generation_experiments(output_root="experiments"):
    """
    Sweep across LOCATIONS x NODE_SIZES x DISTRIBUTIONS x EDGE_TYPES,
    skipping fully_connected for large graphs. Each run is exported to
    its own folder under output_root. Returns a list of result dicts and
    prints a summary table.
    """
    results = []

    for loc in LOCATIONS:
        for size in NODE_SIZES:
            for dist in DISTRIBUTIONS:

                # Guardrail: skip fully_connected on too many nodes.
                if dist == "fully_connected" and size > FULLY_CONNECTED_MAX:
                    print(f"[skip]  {loc} | n={size} | {dist}  (would create "
                          f"{size*(size-1)//2:,} edges)")
                    continue

                for etype in EDGE_TYPES:
                    label = f"{_slug(loc)}__n{size}__{dist}__{etype}"
                    out_dir = os.path.join(output_root, label)
                    print(f"[run]   {label}")

                    try:
                        G, meta = sp.generate_database_graph(
                            location=loc,
                            num_nodes=size,
                            edge_distribution=dist,
                            edge_type=etype,
                            node_type="point",
                        )
                        sp.export_graph(G, meta, out_dir)
                        results.append({
                            "label": label,
                            "location": loc,
                            "n_requested": size,
                            "n_actual": meta["actual_nodes"],
                            "edges": meta["number_of_edges"],
                            "dist": dist,
                            "type": etype,
                            "warnings": len(meta["warnings"]),
                            "status": "ok",
                        })
                    except Exception as e:
                        print(f"        failed: {e}")
                        results.append({
                            "label": label,
                            "location": loc,
                            "n_requested": size,
                            "dist": dist,
                            "type": etype,
                            "status": f"error: {e}",
                        })

    _print_summary(results)
    return results


def _print_summary(results):
    print("\n=== Experiment summary ===")
    header = f"{'label':55s} {'nodes':>6s} {'edges':>8s} {'warn':>5s}  status"
    print(header)
    print("-" * len(header))
    for r in results:
        if r.get("status") == "ok":
            print(f"{r['label']:55s} {r['n_actual']:>6d} {r['edges']:>8d} "
                  f"{r['warnings']:>5d}  ok")
        else:
            print(f"{r['label']:55s} {'-':>6s} {'-':>8s} {'-':>5s}  {r.get('status')}")


# ---------------------------------------------------------------------------
# Example: build a database graph, then a query graph from it.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # 1) Database graph: a small Monrovia, MD point graph.
    db_graph, db_meta = sp.generate_database_graph(
        location="Monrovia, Maryland",
        num_nodes=200,
        edge_distribution="mesh",
        edge_type="metric",
        node_type="point",
    )
    print("[database]")
    print(f"  nodes={db_meta['actual_nodes']}  edges={db_meta['number_of_edges']}")
    print(f"  classes={len(db_meta['actual_unique_classes'])}")

    # 2) Query graph: a 5-node pattern sampled from the database.
    q_graph, q_meta = generate_query_graph(
        db_graph,
        num_nodes=5,
        edge_distribution="mesh",
        unique_classes_mode="follow_database_distribution",
        target_matches=None,
    )
    print("\n[query]")
    print(f"  nodes={q_meta['query_nodes']}  edges={q_meta['query_edges']}")
    print(f"  classes={q_meta['query_classes']}")
    print("  query nodes (with their original db ids):")
    for n, d in q_graph.nodes(data=True):
        print(f"    {n}: db_node_id={d['db_node_id']} "
              f"class={d['osm_class']} name={d.get('name')}")

    # 3) Both can use the same exporter from the database module.
    sp.export_graph(db_graph, db_meta, "spmbench_output/example/database")
    sp.export_graph(q_graph, q_meta, "spmbench_output/example/query")
    print("\nExports written under spmbench_output/example/")

    # 4) To run the full sweep, uncomment:
    # run_generation_experiments(output_root="spmbench_output/experiments")