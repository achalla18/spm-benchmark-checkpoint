#!/usr/bin/env python3
"""
Task 2: Build a point graph from the 100 OSM point objects from Task 1.

Run from the project root:
    python scripts/02_build_point_graph.py

Install packages:
    pip install "osmnx>=2.0,<3.0" "geopandas>=1.0" "shapely>=2.0" networkx pandas numpy scikit-learn matplotlib

What this script does:
- Reads data/points.geojson from Task 1
- Treats each point as a graph node
- Connects each point to its 5 nearest neighbors
- Adds Euclidean distance in meters
- Adds bearing/direction in degrees
- Saves CSV, GraphML, gpickle, and a preview image
"""

from __future__ import annotations

import json
import logging
import math
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from sklearn.neighbors import NearestNeighbors


 
# Basic settings
 
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "task2_outputs"
LOG_DIR = PROJECT_ROOT / "logs"

INPUT_FILE = DATA_DIR / "points.geojson"

K_NEIGHBORS = 5
EXPECTED_POINTS = 100
WGS84 = "EPSG:4326"
FALLBACK_METRIC_CRS = "EPSG:3857"

NODES_CSV = OUTPUT_DIR / "point_graph_nodes.csv"
EDGES_CSV = OUTPUT_DIR / "point_graph_edges.csv"
GRAPHML_FILE = OUTPUT_DIR / "point_graph.graphml"
GPICKLE_FILE = OUTPUT_DIR / "point_graph.gpickle"
PREVIEW_FILE = OUTPUT_DIR / "point_graph_preview.png"

logger = logging.getLogger("task2_point_graph")


def make_folders() -> None:
    for folder in [DATA_DIR, OUTPUT_DIR, LOG_DIR]:
        folder.mkdir(parents=True, exist_ok=True)


def setup_logging() -> None:
    make_folders()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_file = LOG_DIR / f"task2_{timestamp}.log"

    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info("Task 2 started")
    logger.info("Log file: %s", log_file)


def configure_osmnx() -> None:
    ox.settings.use_cache = True
    ox.settings.log_console = False
    logger.info("OSMnx version: %s", ox.__version__)
    logger.info("GeoPandas version: %s", gpd.__version__)
    logger.info("NetworkX version: %s", nx.__version__)


 
#Load & validate 
def load_points() -> gpd.GeoDataFrame:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Could not find {INPUT_FILE}. Run Task 1 first so data/points.geojson exists."
        )

    gdf = gpd.read_file(INPUT_FILE)

    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84)
    else:
        gdf = gdf.to_crs(WGS84)

    logger.info("Loaded %d rows from %s", len(gdf), INPUT_FILE)
    return gdf


def clean_and_check_points(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    gdf = gdf.copy()
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf = gdf[~gdf.geometry.is_empty].copy()

    if len(gdf) != EXPECTED_POINTS:
        raise ValueError(f"Expected exactly {EXPECTED_POINTS} points, but found {len(gdf)}")

    bad_types = sorted(set(gdf.geometry.geom_type) - {"Point"})
    if bad_types:
        raise ValueError(f"This script only accepts Point geometries. Found: {bad_types}")

    gdf = gdf.reset_index(drop=True)

    if "benchmark_id" not in gdf.columns:
        logger.warning("benchmark_id missing, creating point_0001 ... point_0100")
        gdf["benchmark_id"] = [f"point_{i:04d}" for i in range(1, len(gdf) + 1)]

    if "source_type" not in gdf.columns:
        gdf["source_type"] = "point"

    if "osm_id" not in gdf.columns:
        logger.warning("osm_id missing, creating fallback OSM ids")
        gdf["osm_id"] = [f"unknown/{i}" for i in range(1, len(gdf) + 1)]

    if "name" not in gdf.columns:
        gdf["name"] = ""

    gdf["benchmark_id"] = gdf["benchmark_id"].fillna("").astype(str)
    gdf["osm_id"] = gdf["osm_id"].fillna("").astype(str)
    gdf["name"] = gdf["name"].fillna("").astype(str)

    if (gdf["benchmark_id"].str.len() == 0).any():
        raise ValueError("Some rows have missing benchmark_id values")

    logger.info("Point validation passed: exactly 100 Point geometries")
    return gdf


 
#Distance & neighbors 
def get_metric_points(gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, str]:
    """Project points to meters so Euclidean distance is actually in meters."""
    try:
        metric_crs = gdf.estimate_utm_crs()
        if metric_crs is None:
            raise ValueError("estimate_utm_crs returned None")
    except Exception as exc:
        logger.warning("Could not estimate local UTM CRS (%s). Using EPSG:3857.", exc)
        metric_crs = FALLBACK_METRIC_CRS

    projected = gdf.to_crs(metric_crs)
    logger.info("Using projected CRS for distance: %s", projected.crs)
    return projected, str(projected.crs)


def make_knn_edges(projected: gpd.GeoDataFrame, k: int = K_NEIGHBORS) -> pd.DataFrame:
    """Connect every point to its k nearest neighbors."""
    coords = np.column_stack([projected.geometry.x, projected.geometry.y])
    k = min(k, len(coords) - 1)

    model = NearestNeighbors(n_neighbors=k + 1)
    model.fit(coords)
    distances, neighbors = model.kneighbors(coords)

    rows = []
    seen_pairs = set()

    for source_idx in range(len(coords)):
        rank = 1
        for neighbor_position in range(1, k + 1):  
            target_idx = int(neighbors[source_idx, neighbor_position])
            if source_idx == target_idx:
                continue

            pair_key = tuple(sorted((source_idx, target_idx)))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)

            rows.append(
                {
                    "source_idx": source_idx,
                    "target_idx": target_idx,
                    "k_neighbor_rank": rank,
                    "euclidean_distance_m": float(distances[source_idx, neighbor_position]),
                }
            )
            rank += 1

    edges = pd.DataFrame(rows)
    logger.info("Created %d unique nearest-neighbor edges", len(edges))
    return edges


def bearing_degrees(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compass bearing from point 1 to point 2, where north=0 and east=90."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    d_lon = math.radians(lon2 - lon1)

    x = math.sin(d_lon) * math.cos(lat2_rad)
    y = (
        math.cos(lat1_rad) * math.sin(lat2_rad)
        - math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(d_lon)
    )

    return (math.degrees(math.atan2(x, y)) + 360) % 360


 
 
def build_graph(points: gpd.GeoDataFrame, edges: pd.DataFrame) -> nx.Graph:
    """Build the final undirected graph."""
    G = nx.Graph()
    G.graph["crs"] = WGS84

    for idx, row in points.iterrows():
        geom = row.geometry
        node_id = row["benchmark_id"]

        G.add_node(
            node_id,
            node_id=node_id,
            benchmark_id=node_id,
            osm_id=str(row.get("osm_id", "")),
            name=str(row.get("name", "")),
            source_type=str(row.get("source_type", "point")),
            geometry_type="Point",
            latitude=float(geom.y),
            longitude=float(geom.x),
            x=float(geom.x),  
            y=float(geom.y),  
            geometry_wkt=geom.wkt,
            osm_tags=collect_osm_tags(row),
        )

    ids = points["benchmark_id"].tolist()

    for _, row in edges.iterrows():
        source_id = ids[int(row["source_idx"])]
        target_id = ids[int(row["target_idx"])]
        source_node = G.nodes[source_id]
        target_node = G.nodes[target_id]

        G.add_edge(
            source_id,
            target_id,
            source=source_id,
            target=target_id,
            relationship_type="nearest_neighbor",
            k_neighbor_rank=int(row["k_neighbor_rank"]),
            euclidean_distance_m=float(row["euclidean_distance_m"]),
            bearing=bearing_degrees(
                source_node["longitude"],
                source_node["latitude"],
                target_node["longitude"],
                target_node["latitude"],
            ),
            bearing_method="manual_formula",
        )

    logger.info("Graph created: %d nodes, %d edges", G.number_of_nodes(), G.number_of_edges())
    return G


def collect_osm_tags(row: pd.Series) -> str:
    """Store extra OSM columns as a compact JSON string."""
    skip = {
        "geometry",
        "benchmark_id",
        "source_type",
        "osm_id",
        "name",
        "geometry_type",
    }
    tags = {}

    for col, value in row.items():
        if col in skip or value is None:
            continue
        try:
            if pd.isna(value):
                continue
        except Exception:
            pass
        tags[col] = value

    return json.dumps(tags, ensure_ascii=False, default=str)


def try_osmnx_bearings(G: nx.Graph) -> nx.Graph:
    """
    The required output asks for bearings using OSMnx where possible.
    OSMnx expects a directed MultiDiGraph, so we create a temporary one,
    ask OSMnx to add bearings, then copy the values back to our simple graph.

    If this fails, the graph already has manual bearings, so the script still works.
    """
    temp = nx.MultiDiGraph()
    temp.graph["crs"] = WGS84

    for node_id, attrs in G.nodes(data=True):
        temp.add_node(node_id, x=attrs["x"], y=attrs["y"])

    for source, target in G.edges():
        temp.add_edge(source, target)

    try:
        ox.distance.add_edge_lengths(temp)
        ox.bearing.add_edge_bearings(temp)

        for source, target, _, attrs in temp.edges(keys=True, data=True):
            if G.has_edge(source, target):
                G.edges[source, target]["bearing"] = float(attrs["bearing"])
                G.edges[source, target]["bearing_method"] = "osmnx"
                if "length" in attrs:
                    G.edges[source, target]["osmnx_length_m"] = float(attrs["length"])

        logger.info("Added bearings using OSMnx")
    except Exception as exc:
        logger.warning("OSMnx bearing calculation failed. Kept manual bearings. Error: %s", exc)
        for source, target in G.edges():
            G.edges[source, target].setdefault("osmnx_length_m", "")

    return G


def validate_graph(G: nx.Graph) -> None:
    if G.number_of_nodes() != EXPECTED_POINTS:
        raise ValueError(f"Expected {EXPECTED_POINTS} graph nodes, got {G.number_of_nodes()}")
    if G.number_of_edges() == 0:
        raise ValueError("Graph has no edges")
    if nx.number_of_selfloops(G) > 0:
        raise ValueError("Graph contains self-loops")

    for source, target, attrs in G.edges(data=True):
        if "euclidean_distance_m" not in attrs:
            raise ValueError(f"Edge {source}-{target} missing euclidean_distance_m")
        if "bearing" not in attrs:
            raise ValueError(f"Edge {source}-{target} missing bearing")
        if not 0 <= float(attrs["bearing"]) < 360:
            raise ValueError(f"Edge {source}-{target} has invalid bearing")

    logger.info("Graph validation passed")


 
#Send to files
 
def export_nodes_csv(G: nx.Graph) -> None:
    rows = []
    for node_id, attrs in G.nodes(data=True):
        rows.append(
            {
                "node_id": node_id,
                "benchmark_id": attrs.get("benchmark_id", node_id),
                "osm_id": attrs.get("osm_id", ""),
                "name": attrs.get("name", ""),
                "geometry_type": attrs.get("geometry_type", "Point"),
                "latitude": attrs.get("latitude"),
                "longitude": attrs.get("longitude"),
                "x": attrs.get("x"),
                "y": attrs.get("y"),
                "source_type": attrs.get("source_type", "point"),
                "osm_tags": attrs.get("osm_tags", "{}"),
            }
        )

    pd.DataFrame(rows).to_csv(NODES_CSV, index=False)
    logger.info("Wrote %s", NODES_CSV)


def export_edges_csv(G: nx.Graph) -> pd.DataFrame:
    rows = []
    for source, target, attrs in G.edges(data=True):
        rows.append(
            {
                "source": attrs.get("source", source),
                "target": attrs.get("target", target),
                "euclidean_distance_m": attrs.get("euclidean_distance_m"),
                "osmnx_length_m": attrs.get("osmnx_length_m", ""),
                "bearing": attrs.get("bearing"),
                "bearing_method": attrs.get("bearing_method", ""),
                "relationship_type": attrs.get("relationship_type", "nearest_neighbor"),
                "k_neighbor_rank": attrs.get("k_neighbor_rank", ""),
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(EDGES_CSV, index=False)
    logger.info("Wrote %s", EDGES_CSV)
    return df


def export_graph_files(G: nx.Graph) -> None:
    graphml_graph = G.copy()

    
    for _, attrs in graphml_graph.nodes(data=True):
        make_graphml_safe(attrs)
    for _, _, attrs in graphml_graph.edges(data=True):
        make_graphml_safe(attrs)

    nx.write_graphml(graphml_graph, GRAPHML_FILE)
    logger.info("Wrote %s", GRAPHML_FILE)

    with open(GPICKLE_FILE, "wb") as f:
        pickle.dump(G, f, protocol=pickle.HIGHEST_PROTOCOL)
    logger.info("Wrote %s", GPICKLE_FILE)


def make_graphml_safe(attrs: dict) -> None:
    for key, value in list(attrs.items()):
        if value is None:
            attrs[key] = ""
        elif isinstance(value, (dict, list, tuple, set)):
            attrs[key] = json.dumps(value, default=str)
        elif not isinstance(value, (str, int, float, bool)):
            attrs[key] = str(value)


def plot_graph(G: nx.Graph) -> None:
    fig, ax = plt.subplots(figsize=(8, 8), dpi=160)

    for source, target in G.edges():
        x_values = [G.nodes[source]["longitude"], G.nodes[target]["longitude"]]
        y_values = [G.nodes[source]["latitude"], G.nodes[target]["latitude"]]
        ax.plot(x_values, y_values, linewidth=0.6, alpha=0.55)

    xs = [attrs["longitude"] for _, attrs in G.nodes(data=True)]
    ys = [attrs["latitude"] for _, attrs in G.nodes(data=True)]
    ax.scatter(xs, ys, s=18)

    ax.set_title("Task 2 Point Graph")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    fig.savefig(PREVIEW_FILE, bbox_inches="tight")
    plt.close(fig)
    logger.info("Wrote %s", PREVIEW_FILE)


 
#Summary
 
def print_summary(G: nx.Graph, edges_df: pd.DataFrame, projected_crs: str) -> None:
    degrees = [degree for _, degree in G.degree()]

    logger.info("=" * 60)
    logger.info("TASK 2 SUMMARY")
    logger.info("Nodes: %d", G.number_of_nodes())
    logger.info("Edges: %d", G.number_of_edges())
    logger.info("Average degree: %.2f", float(np.mean(degrees)))
    logger.info("Projected CRS used for Euclidean distance: %s", projected_crs)
    logger.info(
        "Euclidean distance m: min=%.2f mean=%.2f max=%.2f",
        edges_df["euclidean_distance_m"].min(),
        edges_df["euclidean_distance_m"].mean(),
        edges_df["euclidean_distance_m"].max(),
    )
    logger.info(
        "Bearing degrees: min=%.2f mean=%.2f max=%.2f",
        edges_df["bearing"].min(),
        edges_df["bearing"].mean(),
        edges_df["bearing"].max(),
    )
    logger.info("First 10 edges:")
    for _, row in edges_df.head(10).iterrows():
        logger.info(
            "  %s -> %s | %.1f m | %.1f deg | rank %s",
            row["source"],
            row["target"],
            row["euclidean_distance_m"],
            row["bearing"],
            row["k_neighbor_rank"],
        )
    logger.info("Outputs:")
    for path in [NODES_CSV, EDGES_CSV, GRAPHML_FILE, GPICKLE_FILE, PREVIEW_FILE]:
        logger.info("  %s", path)
    logger.info("SUCCESS - Task 2 completed. Point graph: %d nodes, %d edges.", G.number_of_nodes(), G.number_of_edges())
    logger.info("=" * 60)


def main() -> int:
    setup_logging()
    configure_osmnx()

    points = load_points()
    points = clean_and_check_points(points)

    projected_points, projected_crs = get_metric_points(points)
    edge_table = make_knn_edges(projected_points, K_NEIGHBORS)

    graph = build_graph(points, edge_table)
    graph = try_osmnx_bearings(graph)
    validate_graph(graph)

    export_nodes_csv(graph)
    edges_df = export_edges_csv(graph)
    export_graph_files(graph)
    plot_graph(graph)

    print_summary(graph, edges_df, projected_crs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
