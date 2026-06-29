"""
SPMBench - Database Graph Generator
===================================
Builds the large "database" graph that future spatial-pattern-matching
algorithms will search. Nodes come from real OpenStreetMap features.

Public API:
    generate_database_graph(...) -> (networkx.Graph, dict)
    export_graph(graph, metadata, output_folder) -> dict of written paths
"""

import os
import csv
import json
import math
import random
import warnings

import osmnx as ox
import networkx as nx
import pandas as pd


# ---------------------------------------------------------------------------
# OSM tag categories per node_type.
# Each "class" is an OSM key=value pair, e.g. "amenity=cafe".
# ---------------------------------------------------------------------------
POINT_TAGS = {"amenity": True, "shop": True, "tourism": True, "leisure": True}
LINE_TAGS = {"highway": True, "waterway": True}
REGION_TAGS = {"building": True, "landuse": True, "leisure": True}

CLASS_KEYS = ("amenity", "shop", "tourism", "leisure",
              "highway", "waterway", "building", "landuse")

# ---------------------------------------------------------------------------
# OSM importance lookup used by scale_free distribution.
# Hubs are picked from HIGH_IMPORTANCE first. Anything in LOW_IMPORTANCE
# gets a small score so it almost never becomes a hub. Everything else is
# middling. Extend these sets as needed.
# ---------------------------------------------------------------------------
HIGH_IMPORTANCE_CLASSES = {
    "amenity=school", "amenity=hospital", "amenity=university",
    "amenity=college", "amenity=townhall", "amenity=courthouse",
    "railway=station", "public_transport=station",
    "highway=motorway", "highway=trunk", "highway=primary",
}
LOW_IMPORTANCE_CLASSES = {
    "natural=tree", "amenity=bench", "amenity=waste_basket",
    "amenity=bicycle_parking", "amenity=post_box",
}


def _osm_importance(osm_class):
    if osm_class in HIGH_IMPORTANCE_CLASSES:
        return 10
    if osm_class in LOW_IMPORTANCE_CLASSES:
        return 1
    return 3


# ---------------------------------------------------------------------------
# Step 1: pull raw OSM features for the chosen geometry type.
# ---------------------------------------------------------------------------
def _fetch_osm_features(location, node_type):
    if node_type == "point":
        tags = POINT_TAGS
    elif node_type == "line":
        tags = LINE_TAGS
    elif node_type == "region":
        tags = REGION_TAGS
    else:
        raise ValueError(f"Unknown node_type: {node_type}")
    return ox.features_from_place(location, tags=tags)


# ---------------------------------------------------------------------------
# Step 2: reduce every feature to a representative point.
# ---------------------------------------------------------------------------
def _to_points(gdf, node_type):
    gdf = gdf.copy()
    if node_type == "point":
        gdf = gdf[gdf.geometry.geom_type == "Point"]
    elif node_type == "line":
        # TODO: full LineString geometry could be preserved later.
        gdf = gdf[gdf.geometry.geom_type.isin(["LineString", "MultiLineString"])]
        gdf["geometry"] = gdf.geometry.centroid
    elif node_type == "region":
        # TODO: full Polygon geometry could be preserved later.
        gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
        gdf["geometry"] = gdf.geometry.centroid
    return gdf


# ---------------------------------------------------------------------------
# Step 3: derive a 'class' per row and filter by unique_classes.
# ---------------------------------------------------------------------------
def _extract_class(row):
    for key in CLASS_KEYS:
        val = row.get(key)
        if val is not None and pd.notna(val):
            return f"{key}={val}"
    return "unknown"


def _filter_by_classes(gdf, unique_classes):
    gdf = gdf.copy()
    gdf["class"] = gdf.apply(_extract_class, axis=1)
    gdf = gdf[gdf["class"] != "unknown"]

    if unique_classes is None:
        return gdf
    if isinstance(unique_classes, list):
        return gdf[gdf["class"].isin(unique_classes)]
    if isinstance(unique_classes, int):
        available = sorted(gdf["class"].unique().tolist())
        if unique_classes >= len(available):
            return gdf
        chosen = random.Random(42).sample(available, unique_classes)
        return gdf[gdf["class"].isin(chosen)]
    raise ValueError("unique_classes must be None, a list, or an int.")


# ---------------------------------------------------------------------------
# Geometry helper: great-circle distance in meters.
# ---------------------------------------------------------------------------
def _haversine_m(lat1, lon1, lat2, lon2):
    R = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _edge_distance(G, u, v):
    du, dv = G.nodes[u], G.nodes[v]
    return _haversine_m(du["lat"], du["lon"], dv["lat"], dv["lon"])


# ---------------------------------------------------------------------------
# Step 4: add nodes to a fresh graph.
# ---------------------------------------------------------------------------
def _add_nodes(G, gdf, use_real_names):
    for i, (_, row) in enumerate(gdf.iterrows()):
        name = row.get("name") if use_real_names else None
        if name is None or pd.isna(name):
            name = f"node_{i}"
        G.add_node(
            i,
            name=name,
            osm_class=row["class"],
            lat=row.geometry.y,
            lon=row.geometry.x,
        )


# ---------------------------------------------------------------------------
# Step 5: edge-distribution strategies. Each populates weighted edges;
# _apply_edge_type then converts/strips/redirects as needed.
# ---------------------------------------------------------------------------
def _connect_mesh(G, k=5):
    """k-nearest neighbors. Every node ends up with a similar degree."""
    nodes = list(G.nodes(data=True))
    for u, du in nodes:
        dists = []
        for v, dv in nodes:
            if u == v:
                continue
            dists.append((_haversine_m(du["lat"], du["lon"],
                                       dv["lat"], dv["lon"]), v))
        dists.sort()
        for d, v in dists[:k]:
            G.add_edge(u, v, weight=d)


def _connect_fully(G):
    """Every pair gets an edge. Only sensible for small N."""
    nodes = list(G.nodes(data=True))
    for i, (u, du) in enumerate(nodes):
        for v, dv in nodes[i + 1:]:
            d = _haversine_m(du["lat"], du["lon"], dv["lat"], dv["lon"])
            G.add_edge(u, v, weight=d)


def _connect_scale_free(G):
    """
    Hubs (chosen by OSM importance) connect to many nodes. Most nodes
    connect to just a couple of hubs. Result: a few high-degree nodes,
    long tail of low-degree nodes.
    """
    nodes = list(G.nodes)
    if len(nodes) < 3:
        return

    # 1. Rank by OSM importance; top ~10% become hubs (at least 2).
    score = {n: _osm_importance(G.nodes[n]["osm_class"]) for n in nodes}
    n_hubs = max(2, len(nodes) // 10)
    hubs = sorted(nodes, key=lambda n: -score[n])[:n_hubs]
    hub_set = set(hubs)
    non_hubs = [n for n in nodes if n not in hub_set]

    rng = random.Random(42)

    # 2. Each hub connects to a chunk of non-hubs.
    hub_fanout = min(len(non_hubs), max(5, len(nodes) // 5))
    for hub in hubs:
        for t in rng.sample(non_hubs, hub_fanout):
            G.add_edge(hub, t, weight=_edge_distance(G, hub, t))

    # 3. Each non-hub also picks a couple of hubs (preferential attachment-lite).
    for node in non_hubs:
        for hub in rng.sample(hubs, min(2, len(hubs))):
            G.add_edge(node, hub, weight=_edge_distance(G, node, hub))


# ---------------------------------------------------------------------------
# Step 6: convert/annotate edges per edge_type.
#   metric       -> keep distance weight, undirected
#   topological  -> drop weights (adjacency only), undirected
#   directional  -> DiGraph, simple lower-id -> higher-id rule
# ---------------------------------------------------------------------------
def _apply_edge_type(G, edge_type):
    if edge_type == "metric":
        return G

    if edge_type == "topological":
        # Adjacency only - reuse whatever edges the distribution produced.
        for _, _, data in G.edges(data=True):
            data.clear()
        return G

    if edge_type == "directional":
        # Simple deterministic rule: lower node_id -> higher node_id.
        # TODO: replace with real OSM logic (highway=*, oneway=yes, junction=roundabout).
        DG = nx.DiGraph()
        DG.add_nodes_from(G.nodes(data=True))
        for u, v, data in G.edges(data=True):
            src, dst = (u, v) if u < v else (v, u)
            DG.add_edge(src, dst, **data)
        return DG

    raise ValueError(f"Unknown edge_type: {edge_type}")


# ---------------------------------------------------------------------------
# Public entry point.
# ---------------------------------------------------------------------------
def generate_database_graph(
    location="Monrovia, Maryland",
    num_nodes=1000,
    edge_type="metric",
    edge_distribution="mesh",
    node_type="point",
    unique_classes=None,
    use_real_names=True,
):
    """
    Build a SPMBench database graph from real OSM features.
    Returns (graph, metadata). Warnings are surfaced both via the warnings
    module and collected in metadata['warnings'].
    """
    warn_log = []

    def _warn(msg):
        warnings.warn(msg)
        warn_log.append(msg)

    # 1. Fetch real OSM features for this location and geometry type.
    gdf = _fetch_osm_features(location, node_type)
    if gdf is None or len(gdf) == 0:
        _warn(f"No OSM features found for '{location}'.")
        return nx.Graph(), _build_meta(location, num_nodes, edge_type,
                                       edge_distribution, node_type,
                                       unique_classes, nx.Graph(), warn_log)

    # 2. Reduce everything to representative points.
    gdf = _to_points(gdf, node_type)

    # 3. Assign a 'class' per feature and filter by unique_classes.
    gdf = _filter_by_classes(gdf, unique_classes)
    if len(gdf) == 0:
        _warn("No features left after class filtering.")
        return nx.Graph(), _build_meta(location, num_nodes, edge_type,
                                       edge_distribution, node_type,
                                       unique_classes, nx.Graph(), warn_log)

    # 4. Cap the sample at the requested num_nodes; warn if we fell short.
    if len(gdf) < num_nodes:
        _warn(f"Only {len(gdf)} OSM features available "
              f"(asked for {num_nodes}). Using all of them.")
        sample = gdf
    else:
        sample = gdf.sample(n=num_nodes, random_state=42)
    sample = sample.reset_index(drop=True)

    # 5. Warn before doing anything ridiculous with edges.
    n = len(sample)
    if edge_distribution == "fully_connected" and n > 500:
        _warn(f"fully_connected on {n} nodes = {n * (n - 1) // 2} edges. "
              "This may be slow and memory-heavy.")

    # 6. Build the graph: add nodes, then edges per the chosen distribution.
    G = nx.Graph()
    _add_nodes(G, sample, use_real_names)

    if edge_distribution == "mesh":
        _connect_mesh(G, k=5)
    elif edge_distribution == "fully_connected":
        _connect_fully(G)
    elif edge_distribution == "scale_free":
        _connect_scale_free(G)
    else:
        raise ValueError(f"Unknown edge_distribution: {edge_distribution}")

    # 7. Adjust edge semantics (metric / topological / directional).
    G = _apply_edge_type(G, edge_type)

    # 8. Build metadata.
    meta = _build_meta(location, num_nodes, edge_type, edge_distribution,
                       node_type, unique_classes, G, warn_log)
    return G, meta


def _build_meta(location, requested_nodes, edge_type, edge_distribution,
                node_type, requested_unique_classes, G, warn_log):
    actual_classes = sorted({d.get("osm_class")
                             for _, d in G.nodes(data=True)
                             if d.get("osm_class")})
    return {
        "location": location,
        "requested_nodes": requested_nodes,
        "actual_nodes": G.number_of_nodes(),
        "number_of_edges": G.number_of_edges(),
        "edge_type": edge_type,
        "edge_distribution": edge_distribution,
        "node_type": node_type,
        "requested_unique_classes": requested_unique_classes,
        "actual_unique_classes": actual_classes,
        "warnings": warn_log,
    }


# ---------------------------------------------------------------------------
# Export.
# ---------------------------------------------------------------------------
def export_graph(graph, metadata, output_folder):
    """
    Write the graph + metadata to disk in five formats:
        graph.graphml, graph.json, nodes.csv, edges.csv, metadata.json
    Returns a dict mapping format name to written file path.
    """
    os.makedirs(output_folder, exist_ok=True)

    # GraphML wants stringifiable attributes; nothing fancy needed for our schema.
    graphml_path = os.path.join(output_folder, "graph.graphml")
    nx.write_graphml(graph, graphml_path)

    # node-link JSON (handy for downstream tools)
    json_path = os.path.join(output_folder, "graph.json")
    with open(json_path, "w") as f:
        json.dump(nx.node_link_data(graph, edges="edges"),
                  f, indent=2, default=str)

    # nodes.csv
    nodes_csv = os.path.join(output_folder, "nodes.csv")
    with open(nodes_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "name", "osm_class", "lat", "lon"])
        for n, d in graph.nodes(data=True):
            w.writerow([n, d.get("name"), d.get("osm_class"),
                        d.get("lat"), d.get("lon")])

    # edges.csv  (weight is blank for topological edges, that's fine)
    edges_csv = os.path.join(output_folder, "edges.csv")
    with open(edges_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "weight"])
        for u, v, d in graph.edges(data=True):
            w.writerow([u, v, d.get("weight", "")])

    # metadata.json
    meta_path = os.path.join(output_folder, "metadata.json")
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2, default=str)

    return {
        "graphml": graphml_path,
        "json": json_path,
        "nodes_csv": nodes_csv,
        "edges_csv": edges_csv,
        "metadata_json": meta_path,
    }


# ---------------------------------------------------------------------------
# Example: build and export a small Monrovia, MD graph.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    G, meta = generate_database_graph(
        location="Monrovia, Maryland",
        num_nodes=200,
        edge_type="metric",
        edge_distribution="mesh",
        node_type="point",
        unique_classes=None,
        use_real_names=True,
    )
    paths = export_graph(G, meta, "spmbench_output/monrovia_demo")

    print("=== SPMBench database graph ===")
    print(f"Nodes: {meta['actual_nodes']}   Edges: {meta['number_of_edges']}")
    print(f"Classes: {len(meta['actual_unique_classes'])}")
    if meta["warnings"]:
        print(f"Warnings: {meta['warnings']}")
    print("\nWrote:")
    for fmt, p in paths.items():
        print(f"  {fmt:14s} {p}")