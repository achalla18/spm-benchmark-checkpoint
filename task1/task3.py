#!/usr/bin/env python3
"""
Task 3: build two separate k-nearest-neighbor graphs:
1. polygon graph from data/polygons.geojson
2. line graph from data/lines.geojson

Run from project root:
    python scripts/03_build_line_polygon_graphs.py

Install:
    pip install "osmnx>=2.0,<3.0" "geopandas>=1.0" "shapely>=2.0" networkx pandas numpy scikit-learn matplotlib

Important:
- The original geometry is preserved in the node GeoJSON files.
- Representative points are used only for nearest-neighbor search, distance, bearing, and plotting.
"""

from __future__ import annotations

import json
import logging
import math
import pickle
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from shapely.geometry import LineString, MultiLineString
from sklearn.neighbors import NearestNeighbors


  
# Basic settings
  
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "task3_outputs"
LOG_DIR = ROOT / "logs"

WGS84 = "EPSG:4326"
FALLBACK_CRS = "EPSG:3857"
EXPECTED_ROWS = 100
K_NEIGHBORS = 5

logger = logging.getLogger("task3")


  
# Setup
  
def setup() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)

    log_file = LOG_DIR / f"task3_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    console_handler = logging.StreamHandler()
    file_handler.setFormatter(fmt)
    console_handler.setFormatter(fmt)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    ox.settings.use_cache = True
    ox.settings.log_console = False

    logger.info("Starting Task 3")
    logger.info("Log file: %s", log_file)
    logger.info("OSMnx %s | GeoPandas %s | NetworkX %s", ox.__version__, gpd.__version__, nx.__version__)


  
# Loading and preparation
  
def load_input(kind: str) -> gpd.GeoDataFrame:
    """Load lines.geojson or polygons.geojson from Task 1."""
    path = DATA_DIR / f"{kind}.geojson"
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Run Task 1 first.")

    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84)
    gdf = gdf.to_crs(WGS84)

    if len(gdf) != EXPECTED_ROWS:
        raise ValueError(f"{kind}: expected {EXPECTED_ROWS} rows, found {len(gdf)}")

    allowed = {"Polygon", "MultiPolygon"} if kind == "polygons" else {"LineString", "MultiLineString"}
    bad_types = sorted(set(gdf.geometry.geom_type) - allowed)
    if bad_types:
        raise ValueError(f"{kind}: unexpected geometry types: {bad_types}")

    if gdf.geometry.isna().any() or gdf.geometry.is_empty.any():
        raise ValueError(f"{kind}: null or empty geometries found")

    logger.info("Loaded %d %s from %s", len(gdf), kind, path)
    return gdf.reset_index(drop=True)


def clean_ids(gdf: gpd.GeoDataFrame, kind: str) -> gpd.GeoDataFrame:
    """Make sure the important ID columns exist."""
    gdf = gdf.copy()
    prefix = "polygon" if kind == "polygons" else "line"

    if "benchmark_id" not in gdf.columns or gdf["benchmark_id"].isna().any():
        gdf["benchmark_id"] = [f"{prefix}_{i:04d}" for i in range(1, len(gdf) + 1)]

    if "source_type" not in gdf.columns:
        gdf["source_type"] = prefix

    if "osm_id" not in gdf.columns:
        gdf["osm_id"] = [f"unknown_{i:04d}" for i in range(1, len(gdf) + 1)]

    if "osm_element_type" not in gdf.columns:
        gdf["osm_element_type"] = ""

    if "name" not in gdf.columns:
        gdf["name"] = ""

    gdf["node_id"] = gdf["benchmark_id"].astype(str)
    return gdf


def representative_point(geom):
    """One point used for graph math, while original geometry stays unchanged."""
    if geom.geom_type in {"Polygon", "MultiPolygon"}:
        return geom.representative_point()  # usually better than centroid for polygons
    if isinstance(geom, LineString):
        return geom.interpolate(0.5, normalized=True)
    if isinstance(geom, MultiLineString):
        return geom.centroid
    return geom.representative_point()


def add_rep_points_and_metrics(gdf: gpd.GeoDataFrame, kind: str) -> tuple[gpd.GeoDataFrame, str]:
    """Add representative point coordinates, plus area/length in meters."""
    gdf = gdf.copy()
    reps = gdf.geometry.apply(representative_point)

    gdf["representative_point_wkt"] = reps.apply(lambda p: p.wkt)
    gdf["representative_longitude"] = reps.x
    gdf["representative_latitude"] = reps.y

    try:
        projected_crs = gdf.estimate_utm_crs()
        if projected_crs is None:
            projected_crs = FALLBACK_CRS
    except Exception:
        projected_crs = FALLBACK_CRS

    projected = gdf.to_crs(projected_crs)
    if kind == "polygons":
        gdf["polygon_area_m2"] = projected.geometry.area
    else:
        gdf["line_length_m"] = projected.geometry.length

    logger.info("%s: representative points ready; projected CRS = %s", kind, projected_crs)
    return gdf, str(projected_crs)


  
# Graph building
  
def manual_bearing(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compass bearing from point 1 to point 2."""
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def make_knn_edges(gdf: gpd.GeoDataFrame, projected_crs: str) -> list[tuple[int, int, int, float]]:
    """Create nearest-neighbor candidate edges using projected coordinates."""
    reps = gpd.GeoSeries.from_wkt(gdf["representative_point_wkt"], crs=WGS84).to_crs(projected_crs)
    coords = np.column_stack([reps.x, reps.y])

    nbrs = NearestNeighbors(n_neighbors=K_NEIGHBORS + 1).fit(coords)
    distances, indices = nbrs.kneighbors(coords)

    edges = []
    for i in range(len(gdf)):
        for rank, j in enumerate(indices[i][1:], start=1):  # skip itself
            edges.append((i, int(j), rank, float(distances[i][rank])))

    return edges


def build_graph(gdf: gpd.GeoDataFrame, projected_crs: str, kind: str) -> nx.Graph:
    """Build an undirected k-nearest-neighbor graph."""
    G = nx.Graph()
    G.graph["crs"] = WGS84

    metric_col = "polygon_area_m2" if kind == "polygons" else "line_length_m"

    for _, row in gdf.iterrows():
        node_id = row["node_id"]
        G.add_node(
            node_id,
            benchmark_id=row["benchmark_id"],
            source_type=row["source_type"],
            osm_id=str(row.get("osm_id", "")),
            osm_element_type=str(row.get("osm_element_type", "")),
            name="" if pd.isna(row.get("name", "")) else str(row.get("name", "")),
            geometry_type=row.geometry.geom_type,
            geometry_wkt=row.geometry.wkt,
            representative_latitude=float(row["representative_latitude"]),
            representative_longitude=float(row["representative_longitude"]),
            representative_point_wkt=row["representative_point_wkt"],
            x=float(row["representative_longitude"]),
            y=float(row["representative_latitude"]),
            **{metric_col: float(row[metric_col])},
        )

    # Add one edge per unordered pair.
    for i, j, rank, distance_m in make_knn_edges(gdf, projected_crs):
        source = gdf.loc[i, "node_id"]
        target = gdf.loc[j, "node_id"]
        if source == target or G.has_edge(source, target):
            continue

        lon1 = G.nodes[source]["x"]
        lat1 = G.nodes[source]["y"]
        lon2 = G.nodes[target]["x"]
        lat2 = G.nodes[target]["y"]

        G.add_edge(
            source,
            target,
            source=source,
            target=target,
            source_benchmark_id=source,
            target_benchmark_id=target,
            source_type=G.nodes[source]["source_type"],
            target_type=G.nodes[target]["source_type"],
            relationship_type="nearest_neighbor",
            k_neighbor_rank=int(rank),
            euclidean_distance_m=distance_m,
            bearing=manual_bearing(lon1, lat1, lon2, lat2),
            bearing_method="manual_formula",
        )

    logger.info("%s graph: %d nodes, %d edges", kind, G.number_of_nodes(), G.number_of_edges())
    return G


def validate_graph(G: nx.Graph, kind: str) -> None:
    if G.number_of_nodes() != EXPECTED_ROWS:
        raise ValueError(f"{kind}: expected {EXPECTED_ROWS} nodes, found {G.number_of_nodes()}")
    if G.number_of_edges() == 0:
        raise ValueError(f"{kind}: graph has no edges")
    if nx.number_of_selfloops(G) > 0:
        raise ValueError(f"{kind}: graph has self-loops")

    for u, v, data in G.edges(data=True):
        for col in ["euclidean_distance_m", "bearing", "relationship_type", "k_neighbor_rank"]:
            if col not in data:
                raise ValueError(f"{kind}: edge {u}-{v} missing {col}")


  
# Export helpers
  
def graph_to_csvs(G: nx.Graph, prefix: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    node_rows = []
    for node_id, data in G.nodes(data=True):
        row = {"node_id": node_id}
        row.update(data)
        node_rows.append(row)

    edge_rows = []
    for u, v, data in G.edges(data=True):
        row = {"source": data.get("source", u), "target": data.get("target", v)}
        row.update(data)
        edge_rows.append(row)

    nodes_df = pd.DataFrame(node_rows)
    edges_df = pd.DataFrame(edge_rows)

    nodes_df.to_csv(OUT_DIR / f"{prefix}_graph_nodes.csv", index=False)
    edges_df.to_csv(OUT_DIR / f"{prefix}_graph_edges.csv", index=False)
    return nodes_df, edges_df


def export_node_geojson(gdf: gpd.GeoDataFrame, prefix: str) -> None:
    """Export nodes with original geometry preserved as active geometry."""
    out = gdf.copy()
    for col in out.columns:
        if col == "geometry":
            continue
        if out[col].dtype == object:
            out[col] = out[col].apply(lambda v: v if isinstance(v, (str, int, float, bool)) or v is None else json.dumps(v, default=str))
    out.to_file(OUT_DIR / f"{prefix}_graph_nodes.geojson", driver="GeoJSON")


def export_graph_files(G: nx.Graph, prefix: str) -> None:
    # GraphML needs simple Python values only.
    graphml_graph = G.copy()
    for _, data in graphml_graph.nodes(data=True):
        for key, value in list(data.items()):
            if value is None:
                data[key] = ""
    for _, _, data in graphml_graph.edges(data=True):
        for key, value in list(data.items()):
            if value is None:
                data[key] = ""

    nx.write_graphml(graphml_graph, OUT_DIR / f"{prefix}_graph.graphml")
    with open(OUT_DIR / f"{prefix}_graph.gpickle", "wb") as f:
        pickle.dump(G, f, protocol=pickle.HIGHEST_PROTOCOL)


def plot_graph(G: nx.Graph, gdf: gpd.GeoDataFrame, prefix: str) -> None:
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)

    # Draw original OSM shapes lightly.
    try:
        gdf.plot(ax=ax, color="lightgray", edgecolor="gray", linewidth=0.5)
    except Exception:
        pass

    # Draw graph edges.
    for u, v in G.edges():
        ax.plot(
            [G.nodes[u]["x"], G.nodes[v]["x"]],
            [G.nodes[u]["y"], G.nodes[v]["y"]],
            linewidth=0.5,
            alpha=0.6,
        )

    # Draw representative points.
    ax.scatter(
        [data["x"] for _, data in G.nodes(data=True)],
        [data["y"] for _, data in G.nodes(data=True)],
        s=12,
    )

    ax.set_title(f"{prefix.title()} Graph: original geometries + kNN edges")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    fig.savefig(OUT_DIR / f"{prefix}_graph_preview.png", bbox_inches="tight")
    plt.close(fig)


def export_everything(G: nx.Graph, gdf: gpd.GeoDataFrame, prefix: str) -> pd.DataFrame:
    _, edges_df = graph_to_csvs(G, prefix)
    export_node_geojson(gdf, prefix)
    export_graph_files(G, prefix)
    plot_graph(G, gdf, prefix)
    logger.info("Wrote all %s graph outputs", prefix)
    return edges_df


  
# Main workflow
  
def run_one(kind: str) -> tuple[int, int]:
    prefix = "polygon" if kind == "polygons" else "line"
    logger.info("Building %s graph", prefix)

    gdf = load_input(kind)
    gdf = clean_ids(gdf, kind)
    gdf, projected_crs = add_rep_points_and_metrics(gdf, kind)

    G = build_graph(gdf, projected_crs, kind)
    validate_graph(G, kind)
    edges_df = export_everything(G, gdf, prefix)

    logger.info(
        "%s summary: nodes=%d edges=%d avg_degree=%.2f distance_mean=%.2f bearing_mean=%.2f",
        prefix,
        G.number_of_nodes(),
        G.number_of_edges(),
        float(np.mean([degree for _, degree in G.degree()])),
        float(edges_df["euclidean_distance_m"].mean()),
        float(edges_df["bearing"].mean()),
    )
    return G.number_of_nodes(), G.number_of_edges()


def main() -> int:
    setup()

    polygon_nodes, polygon_edges = run_one("polygons")
    line_nodes, line_edges = run_one("lines")

    logger.info("SUCCESS - Task 3 completed.")
    logger.info("Polygon graph: %d nodes, %d edges", polygon_nodes, polygon_edges)
    logger.info("Line graph: %d nodes, %d edges", line_nodes, line_edges)
    logger.info("Outputs written to %s", OUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
