#!/usr/bin/env python3
"""
Task 4: Compute topological relationships between the OSM geometries.

Run from the project root:
    python scripts/04_compute_topological_relationships.py

Install packages:
    pip install "geopandas>=1.0" "shapely>=2.0" networkx pandas numpy matplotlib pyogrio rtree

What this does:
- Loads the 100 points, 100 lines, and 100 polygons from Task 1 GeoJSON files.
- Keeps the original geometries.
- Finds topological relationships such as intersects, contains, within, touches, crosses, overlaps.
- Uses QQESPM toporel.py if it is available; otherwise uses Shapely directly.
- Writes node files, edge files, a NetworkX graph, a summary JSON, and a preview image.
"""

from __future__ import annotations

import json
import logging
import os
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import shapely
from shapely.geometry import LineString


   
# Settings
   
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "task4_outputs"
LOG_DIR = ROOT / "logs"

POINTS_FILE = DATA_DIR / "points.geojson"
LINES_FILE = DATA_DIR / "lines.geojson"
POLYGONS_FILE = DATA_DIR / "polygons.geojson"

INCLUDE_DISJOINT = False

EXPECTED_PER_TYPE = 100
EXPECTED_TOTAL = 300
WGS84 = "EPSG:4326"

OUTPUTS = {
    "nodes_csv": OUT_DIR / "topology_nodes.csv",
    "nodes_geojson": OUT_DIR / "topology_nodes.geojson",
    "edges_csv": OUT_DIR / "topology_edges.csv",
    "edges_geojson": OUT_DIR / "topology_edges.geojson",
    "graphml": OUT_DIR / "topology_graph.graphml",
    "gpickle": OUT_DIR / "topology_graph.gpickle",
    "summary": OUT_DIR / "topology_summary.json",
    "preview": OUT_DIR / "topology_preview.png",
}

RELATIONS = [
    "equals",
    "touches",
    "contains",
    "covers",
    "intersects",
    "within",
    "coveredby",
    "crosses",
    "overlaps",
]

SYMMETRIC_RELATIONS = {"equals", "disjoint", "touches", "intersects", "crosses", "overlaps"}

LOG = logging.getLogger("task4")


   
# Basic setup
   
def setup() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)

    log_file = LOG_DIR / f"task4_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.log"
    LOG.setLevel(logging.INFO)
    LOG.handlers.clear()

    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%H:%M:%S")

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(fmt)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)

    LOG.addHandler(file_handler)
    LOG.addHandler(console_handler)

    LOG.info("Task 4 started")
    LOG.info("Log file: %s", log_file)
    LOG.info("Versions: geopandas=%s shapely=%s networkx=%s pandas=%s",
             gpd.__version__, shapely.__version__, nx.__version__, pd.__version__)


   
# QQESPM import
   
def find_toporel_module():
    """Try to import QQESPM's toporel.py if the user placed it in the project."""
    possible_paths = [
        ROOT / "toporel.py",
        ROOT / "scripts" / "toporel.py",
        ROOT / "qqespm" / "toporel.py",
        ROOT / "QQESPM" / "toporel.py",
        ROOT / "external" / "qqespm" / "toporel.py",
    ]

    for folder in ROOT.iterdir():
        if folder.is_dir():
            possible_paths.append(folder / "toporel.py")

    for path in possible_paths:
        if path.exists():
            sys.path.insert(0, str(path.parent))
            try:
                import toporel  # type: ignore
                LOG.info("Using QQESPM toporel.py from %s", path)
                return toporel
            except Exception as exc:
                LOG.warning("Found toporel.py at %s, but import failed: %s", path, exc)

    LOG.info("QQESPM toporel.py not found. Using Shapely fallback functions.")
    return None


   
# Load and cleaning
   
def load_layer(path: Path, source_type: str) -> gpd.GeoDataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Run Task 1 first.")

    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84)
    gdf = gdf.to_crs(WGS84)

    if len(gdf) != EXPECTED_PER_TYPE:
        raise ValueError(f"{path.name} should have {EXPECTED_PER_TYPE} rows, but has {len(gdf)}")

    gdf = gdf.copy().reset_index(drop=True)
    gdf["source_type"] = source_type

    if "benchmark_id" not in gdf.columns or gdf["benchmark_id"].isna().any():
        LOG.warning("%s is missing benchmark_id. Creating fallback IDs.", path.name)
        gdf["benchmark_id"] = [f"{source_type}_{i + 1:04d}" for i in range(len(gdf))]

    if "osm_id" not in gdf.columns:
        gdf["osm_id"] = gdf.get("id", pd.Series(range(len(gdf)))).astype(str)

    if "name" not in gdf.columns:
        gdf["name"] = ""
    gdf["name"] = gdf["name"].fillna("").astype(str)

    gdf["geometry_type"] = gdf.geometry.geom_type

    if gdf.geometry.isna().any() or gdf.geometry.is_empty.any():
        raise ValueError(f"{path.name} has null or empty geometries")

    LOG.info("Loaded %d %s geometries from %s", len(gdf), source_type, path)
    return gdf


def repair_geometries(gdf: gpd.GeoDataFrame, label: str) -> gpd.GeoDataFrame:
    """Try to repair invalid geometries without changing valid ones."""
    fixed = gdf.copy()
    new_geoms = []
    bad_rows = []

    for i, geom in enumerate(fixed.geometry):
        g = geom
        if not g.is_valid:
            try:
                g = shapely.make_valid(g)
            except Exception:
                pass

            if (g is None or g.is_empty or not g.is_valid) and geom.geom_type in {"Polygon", "MultiPolygon"}:
                try:
                    g = geom.buffer(0)
                except Exception:
                    pass

        if g is None or g.is_empty or not g.is_valid:
            bad_rows.append(i)
            continue

        new_geoms.append(g)

    if bad_rows:
        raise ValueError(f"{label} has {len(bad_rows)} geometries that could not be repaired: {bad_rows[:10]}")

    fixed.geometry = new_geoms
    fixed["geometry_type"] = fixed.geometry.geom_type
    return fixed


def load_all_nodes() -> gpd.GeoDataFrame:
    points = repair_geometries(load_layer(POINTS_FILE, "point"), "points")
    lines = repair_geometries(load_layer(LINES_FILE, "line"), "lines")
    polygons = repair_geometries(load_layer(POLYGONS_FILE, "polygon"), "polygons")

    keep = ["benchmark_id", "source_type", "osm_id", "name", "geometry_type", "geometry"]
    nodes = gpd.GeoDataFrame(
        pd.concat([points[keep], lines[keep], polygons[keep]], ignore_index=True),
        geometry="geometry",
        crs=WGS84,
    )
    nodes.insert(0, "node_id", nodes["benchmark_id"])

    if len(nodes) != EXPECTED_TOTAL:
        raise ValueError(f"Expected {EXPECTED_TOTAL} combined nodes, got {len(nodes)}")
    if nodes["benchmark_id"].duplicated().any():
        raise ValueError("benchmark_id values must be unique")

    LOG.info("Combined dataset: %d total nodes", len(nodes))
    LOG.info("Node counts: %s", nodes["source_type"].value_counts().to_dict())
    return nodes


   
# Topology relationships
   
def shapely_relation(rel: str, a, b) -> bool:
    """Fallback relationship checks using Shapely."""
    if rel == "equals":
        return a.equals(b)
    if rel == "disjoint":
        return a.disjoint(b)
    if rel == "touches":
        return a.touches(b)
    if rel == "contains":
        return a.contains(b)
    if rel == "covers":
        return a.covers(b)
    if rel == "intersects":
        return a.intersects(b)
    if rel == "within":
        return a.within(b)
    if rel == "coveredby":
        return a.covered_by(b) if hasattr(a, "covered_by") else b.covers(a)
    if rel == "crosses":
        return a.crosses(b)
    if rel == "overlaps":
        return a.overlaps(b)
    raise ValueError(f"Unknown relation: {rel}")


TOPOREL_NAMES = {
    "equals": "rel_equals",
    "disjoint": "rel_disjoint",
    "touches": "rel_touches",
    "contains": "rel_contains",
    "covers": "rel_covers",
    "intersects": "rel_intersects",
    "within": "rel_within",
    "coveredby": "rel_coveredby",
    "crosses": "rel_crosses",
    "overlaps": "rel_partially_overlaps",
}


def check_relation(rel: str, a, b, toporel_module):
    """Use QQESPM if possible. If a QQESPM function fails, use Shapely."""
    if toporel_module is not None:
        func = getattr(toporel_module, TOPOREL_NAMES[rel], None)
        if func is not None:
            try:
                return bool(func(a, b)), "qqespm_toporel"
            except Exception:
                # Some older QQESPM code can break on Shapely 2.x for one relation.
                pass
    return bool(shapely_relation(rel, a, b)), "shapely_fallback"


def candidate_pairs(nodes: gpd.GeoDataFrame) -> list[tuple[int, int]]:

    n = len(nodes)

    if INCLUDE_DISJOINT:
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        LOG.info("Candidate pairs: %d all pairs", len(pairs))
        return pairs

    hits = nodes.sindex.query(nodes.geometry, predicate="intersects")
    pairs = set()
    for a, b in zip(hits[0], hits[1]):
        if a == b:
            continue
        i, j = sorted((int(a), int(b)))
        pairs.add((i, j))

    pairs = sorted(pairs)
    LOG.info("Candidate pairs: %d bbox/intersection pairs", len(pairs))
    return pairs


def build_topology_edges(nodes: gpd.GeoDataFrame, toporel_module) -> pd.DataFrame:
    geoms = nodes.geometry.tolist()
    ids = nodes["benchmark_id"].tolist()
    source_types = nodes["source_type"].tolist()
    geom_types = nodes["geometry_type"].tolist()

    relations_to_check = RELATIONS.copy()
    if INCLUDE_DISJOINT:
        relations_to_check = ["disjoint"] + relations_to_check

    rows = []
    edge_num = 1

    for i, j in candidate_pairs(nodes):
        for src, dst in [(i, j), (j, i)]:
            a = geoms[src]
            b = geoms[dst]
            de9im = a.relate(b)

            for rel in relations_to_check:
                ok, method = check_relation(rel, a, b, toporel_module)
                if not ok:
                    continue

                rows.append({
                    "edge_id": f"topo_{edge_num:06d}",
                    "source": ids[src],
                    "target": ids[dst],
                    "source_benchmark_id": ids[src],
                    "target_benchmark_id": ids[dst],
                    "source_type": source_types[src],
                    "target_type": source_types[dst],
                    "source_geometry_type": geom_types[src],
                    "target_geometry_type": geom_types[dst],
                    "relationship": rel,
                    "de9im": de9im,
                    "is_symmetric": rel in SYMMETRIC_RELATIONS,
                    "method": method,
                })
                edge_num += 1

    edges = pd.DataFrame(rows)
    LOG.info("Created %d topology edges", len(edges))
    if not edges.empty:
        LOG.info("Relationship counts: %s", edges["relationship"].value_counts().to_dict())
    return edges


   
# Graph and exports
   
def representative_point(geom):
    """A small helper used only for drawing edge lines in the preview/GeoJSON."""
    if geom.geom_type == "Point":
        return geom
    if geom.geom_type in {"Polygon", "MultiPolygon"}:
        return geom.representative_point()
    if geom.geom_type == "LineString":
        return geom.interpolate(0.5, normalized=True)
    if geom.geom_type == "MultiLineString":
        return geom.centroid
    return geom.representative_point()


def build_graph(nodes: gpd.GeoDataFrame, edges: pd.DataFrame) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph()
    graph.graph["crs"] = WGS84

    for _, row in nodes.iterrows():
        graph.add_node(
            row["benchmark_id"],
            benchmark_id=row["benchmark_id"],
            source_type=row["source_type"],
            osm_id=str(row["osm_id"]),
            name=str(row["name"]),
            geometry_type=row["geometry_type"],
            geometry_wkt=row.geometry.wkt,
        )

    for _, row in edges.iterrows():
        graph.add_edge(
            row["source"],
            row["target"],
            key=row["edge_id"],
            edge_id=row["edge_id"],
            relationship=row["relationship"],
            de9im=row["de9im"],
            is_symmetric=bool(row["is_symmetric"]),
            method=row["method"],
            source_type=row["source_type"],
            target_type=row["target_type"],
            source_geometry_type=row["source_geometry_type"],
            target_geometry_type=row["target_geometry_type"],
            source_benchmark_id=row["source_benchmark_id"],
            target_benchmark_id=row["target_benchmark_id"],
        )

    LOG.info("Graph built: %d nodes, %d directed edges", graph.number_of_nodes(), graph.number_of_edges())
    return graph


def save_nodes(nodes: gpd.GeoDataFrame) -> None:
    csv = nodes.copy()
    csv["geometry_wkt"] = csv.geometry.apply(lambda g: g.wkt)
    csv.drop(columns="geometry").to_csv(OUTPUTS["nodes_csv"], index=False)
    LOG.info("Wrote %s", OUTPUTS["nodes_csv"])

    nodes.to_file(OUTPUTS["nodes_geojson"], driver="GeoJSON")
    LOG.info("Wrote %s", OUTPUTS["nodes_geojson"])


def save_edges(edges: pd.DataFrame, nodes: gpd.GeoDataFrame) -> None:
    edges.to_csv(OUTPUTS["edges_csv"], index=False)
    LOG.info("Wrote %s", OUTPUTS["edges_csv"])

    rep = {row["benchmark_id"]: representative_point(row.geometry) for _, row in nodes.iterrows()}
    lines = []
    records = []

    for _, row in edges.iterrows():
        a = rep[row["source"]]
        b = rep[row["target"]]
        if a.equals(b):
            b = shapely.Point(b.x + 1e-9, b.y + 1e-9)
        lines.append(LineString([(a.x, a.y), (b.x, b.y)]))
        records.append(row.to_dict())

    edge_gdf = gpd.GeoDataFrame(records, geometry=lines, crs=WGS84)
    edge_gdf.to_file(OUTPUTS["edges_geojson"], driver="GeoJSON")
    LOG.info("Wrote %s", OUTPUTS["edges_geojson"])


def graphml_safe_copy(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """GraphML only accepts simple strings/numbers/booleans."""
    safe = graph.copy()
    for _, attrs in safe.nodes(data=True):
        clean_attributes(attrs)
    for _, _, attrs in safe.edges(data=True):
        clean_attributes(attrs)
    return safe


def clean_attributes(attrs: dict) -> None:
    for key, value in list(attrs.items()):
        if value is None:
            attrs[key] = ""
        elif not isinstance(value, (str, int, float, bool)):
            attrs[key] = json.dumps(value, default=str)


def save_graph(graph: nx.MultiDiGraph) -> None:
    nx.write_graphml(graphml_safe_copy(graph), OUTPUTS["graphml"])
    LOG.info("Wrote %s", OUTPUTS["graphml"])

    with open(OUTPUTS["gpickle"], "wb") as f:
        pickle.dump(graph, f, protocol=pickle.HIGHEST_PROTOCOL)
    LOG.info("Wrote %s", OUTPUTS["gpickle"])


def save_summary(nodes: gpd.GeoDataFrame, edges: pd.DataFrame, toporel_found: bool) -> None:
    if edges.empty:
        relationship_counts = {}
        pair_counts = {}
        method_used = "none"
    else:
        relationship_counts = edges["relationship"].value_counts().to_dict()
        pair_counts = (
            edges.assign(pair=edges["source_type"] + "->" + edges["target_type"])
            .groupby("pair")
            .size()
            .to_dict()
        )
        method_used = "qqespm_toporel" if (edges["method"] == "qqespm_toporel").any() else "shapely_fallback"

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_nodes": int(len(nodes)),
        "total_edges": int(len(edges)),
        "node_counts_by_source_type": nodes["source_type"].value_counts().to_dict(),
        "edge_counts_by_relationship": relationship_counts,
        "edge_counts_by_source_target_type": pair_counts,
        "include_disjoint": INCLUDE_DISJOINT,
        "method_used": method_used,
        "qqespm_toporel_imported": bool(toporel_found),
        "input_files": [str(POINTS_FILE), str(LINES_FILE), str(POLYGONS_FILE)],
        "output_files": {k: str(v) for k, v in OUTPUTS.items()},
    }

    with open(OUTPUTS["summary"], "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    LOG.info("Wrote %s", OUTPUTS["summary"])


def plot_preview(nodes: gpd.GeoDataFrame, edges: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 10), dpi=160)

    polygons = nodes[nodes["source_type"] == "polygon"]
    lines = nodes[nodes["source_type"] == "line"]
    points = nodes[nodes["source_type"] == "point"]

    if not polygons.empty:
        polygons.plot(ax=ax, color="lightgray", edgecolor="gray", linewidth=0.4)
    if not lines.empty:
        lines.plot(ax=ax, color="steelblue", linewidth=0.6)
    if not points.empty:
        points.plot(ax=ax, color="black", markersize=8)

    if not edges.empty:
        rep = {row["benchmark_id"]: representative_point(row.geometry) for _, row in nodes.iterrows()}
        sample = edges.sample(min(200, len(edges)), random_state=0)
        for _, row in sample.iterrows():
            a = rep[row["source"]]
            b = rep[row["target"]]
            ax.plot([a.x, b.x], [a.y, b.y], color="red", linewidth=0.4, alpha=0.5)

    ax.set_title("Task 4: Topological Relationship Edges")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    fig.savefig(OUTPUTS["preview"], bbox_inches="tight")
    plt.close(fig)
    LOG.info("Wrote %s", OUTPUTS["preview"])


def check_outputs() -> None:
    missing = [str(path) for path in OUTPUTS.values() if not path.exists()]
    if missing:
        raise RuntimeError("Missing output files: " + ", ".join(missing))


   
# Main
   
def main() -> int:
    setup()
    toporel = find_toporel_module()

    nodes = load_all_nodes()
    edges = build_topology_edges(nodes, toporel)

    if edges.empty:
        LOG.warning("No topology edges were found. If you want disjoint edges too, set INCLUDE_DISJOINT = True.")

    graph = build_graph(nodes, edges)

    save_nodes(nodes)
    save_edges(edges, nodes)
    save_graph(graph)
    save_summary(nodes, edges, toporel is not None)
    plot_preview(nodes, edges)
    check_outputs()

    LOG.info("SUCCESS - Task 4 completed.")
    LOG.info("Topology graph: %d nodes, %d topology edges.", graph.number_of_nodes(), len(edges))
    LOG.info("Outputs written to %s", OUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
