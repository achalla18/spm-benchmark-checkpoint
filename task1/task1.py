# TASK 1 - Extract OpenStreetMap features for the benchmark
#   pip install "osmnx>=2.0,<3.0" "geopandas>=1.0" "shapely>=2.0" pandas

# What this script does:
#   1. Pulls 100 points, 100 lines, and 100 polygons from OpenStreetMap.
#   2. Saves full geometry-preserving GeoJSON files in data/.
#   3. Saves easy-to-read CSV summaries in outputs/.
#   4. Keeps original geometries unchanged so later scripts can compute topology.

from __future__ import annotations

import inspect
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import pandas as pd
from shapely.geometry.base import BaseGeometry

try:
    from shapely import make_valid
except Exception:
    make_valid = None

PLACE = "Monrovia, Maryland, USA"

TARGET_COUNT = 100
MAX_EXPANSION_STEPS = 8
EXPANSION_GROWTH = 1.75

WGS84 = "EPSG:4326"
METRIC_CRS = "EPSG:3857"

POINT_TAGS = {"amenity": True, "shop": True, "tourism": True}
LINE_TAGS = {"highway": True, "waterway": True}
POLYGON_TAGS = {
    "building": True,
    "leisure": True,
    "landuse": True,
    "natural": ["water", "wood", "scrub", "wetland"],
}

POINT_TYPES = {"Point"}
LINE_TYPES = {"LineString", "MultiLineString"}
POLYGON_TYPES = {"Polygon", "MultiPolygon"}

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "task1_outputs"
LOG_DIR = ROOT / "logs"


#Setup

def make_folders() -> None:
    for folder in [DATA_DIR, OUTPUT_DIR, LOG_DIR]:
        folder.mkdir(parents=True, exist_ok=True)


def start_logger() -> logging.Logger:
    make_folders()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_file = LOG_DIR / f"task1_{timestamp}.log"

    logger = logging.getLogger("task1")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info("Writing log to %s", log_file)
    return logger


def configure_osmnx(logger: logging.Logger) -> None:
    ox.settings.use_cache = True
    ox.settings.log_console = False
    ox.settings.cache_folder = str(DATA_DIR / "_osmnx_cache")
    ox.settings.requests_timeout = 180

    logger.info("OSMnx version: %s", ox.__version__)
    logger.info("GeoPandas version: %s", gpd.__version__)


#OSMnx helpers

def get_features_from_place(place: str, tags: dict) -> gpd.GeoDataFrame:
    return ox.features.features_from_place(place, tags=tags)


def get_features_from_bbox(
    west: float,
    south: float,
    east: float,
    north: float,
    tags: dict,
) -> gpd.GeoDataFrame:

    fn = ox.features.features_from_bbox
    params = inspect.signature(fn).parameters

    if "bbox" in params:
        return fn(bbox=(west, south, east, north), tags=tags)

    return fn(north, south, east, west, tags=tags)  # type: ignore[misc]


def geocode_bbox(place: str) -> tuple[float, float, float, float]:
    area = ox.geocode_to_gdf(place)
    west, south, east, north = area.total_bounds
    return float(west), float(south), float(east), float(north)


#Cleanings

def flatten_osm_index(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    gdf = gdf.reset_index()

    if {"element", "id"}.issubset(gdf.columns):
        gdf["osm_element_type"] = gdf["element"].astype(str)
        gdf["osm_numeric_id"] = gdf["id"].astype(str)
        gdf["osm_id"] = gdf["osm_element_type"] + "/" + gdf["osm_numeric_id"]
    elif "osmid" in gdf.columns:
        gdf["osm_element_type"] = ""
        gdf["osm_numeric_id"] = gdf["osmid"].astype(str)
        gdf["osm_id"] = "unknown/" + gdf["osm_numeric_id"]
    else:
        gdf["osm_element_type"] = ""
        gdf["osm_numeric_id"] = gdf.index.astype(str)
        gdf["osm_id"] = "unknown/" + gdf["osm_numeric_id"]

    return gdf


def try_fix_geometry(geom: BaseGeometry, allowed_types: set[str]) -> BaseGeometry | None:
    """Fix invalid geometries only when it is safe to do so."""
    if geom is None or geom.is_empty:
        return None

    fixed = geom

    if not fixed.is_valid and make_valid is not None:
        try:
            fixed = make_valid(fixed)
        except Exception:
            fixed = geom

    if (
        fixed is not None
        and not fixed.is_valid
        and fixed.geom_type in POLYGON_TYPES
        and allowed_types == POLYGON_TYPES
    ):
        try:
            fixed = fixed.buffer(0)
        except Exception:
            return None

    if fixed is None or fixed.is_empty:
        return None

    if not fixed.is_valid:
        return None

    if fixed.geom_type not in allowed_types:
        return None

    return fixed


def keep_good_geometries(
    gdf: gpd.GeoDataFrame,
    allowed_types: set[str],
    logger: logging.Logger,
) -> gpd.GeoDataFrame:

    if gdf is None or gdf.empty:
        return gpd.GeoDataFrame(geometry=[], crs=WGS84)

    original_count = len(gdf)

    gdf = gdf[gdf.geometry.notna()].copy()
    gdf = gdf[~gdf.geometry.is_empty].copy()

    rows_to_keep = []
    fixed_geometries = []
    repaired_count = 0

    for idx, geom in gdf.geometry.items():
        was_valid = geom.is_valid
        fixed = try_fix_geometry(geom, allowed_types)

        if fixed is None:
            continue

        if not was_valid and fixed.is_valid:
            repaired_count += 1

        rows_to_keep.append(idx)
        fixed_geometries.append(fixed)

    cleaned = gdf.loc[rows_to_keep].copy()
    cleaned.geometry = fixed_geometries
    cleaned = cleaned[cleaned.geometry.geom_type.isin(allowed_types)].copy()
    cleaned = gpd.GeoDataFrame(cleaned, geometry="geometry", crs=WGS84)

    logger.info(
        "Geometry cleanup: started with %d, repaired %d, kept %d allowed geometries",
        original_count,
        repaired_count,
        len(cleaned),
    )

    return cleaned.reset_index(drop=True)


def remove_duplicates(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.empty:
        return gdf

    if "osm_id" in gdf.columns:
        gdf = gdf.drop_duplicates(subset="osm_id", keep="first")

    return gpd.GeoDataFrame(gdf, geometry="geometry", crs=WGS84).reset_index(drop=True)


def check_geometry_contract(
    gdf: gpd.GeoDataFrame,
    allowed_types: set[str],
    label: str,
) -> None:
    if len(gdf) != TARGET_COUNT:
        raise ValueError(f"{label}: expected {TARGET_COUNT} rows, got {len(gdf)}")

    bad_types = sorted(set(gdf.geometry.geom_type) - allowed_types)
    if bad_types:
        raise ValueError(f"{label}: found wrong geometry types: {bad_types}")

    if gdf.geometry.isna().any() or gdf.geometry.is_empty.any():
        raise ValueError(f"{label}: found null or empty geometry")

    if not all(isinstance(g, BaseGeometry) for g in gdf.geometry):
        raise ValueError(f"{label}: found non-Shapely geometry")


#Extraction

def collect_features(
    label: str,
    source_type: str,
    tags: dict,
    allowed_types: set[str],
    logger: logging.Logger,
) -> gpd.GeoDataFrame:

    logger.info("=" * 70)
    logger.info("Collecting %s", label)

    pieces = []

    try:
        raw = get_features_from_place(PLACE, tags)
        logger.info("%s place query returned %d raw rows", label, len(raw))

        raw = flatten_osm_index(raw)
        clean = keep_good_geometries(raw, allowed_types, logger)
        pieces.append(clean)
    except Exception as exc:
        logger.warning("%s place query failed: %s", label, exc)

    collected = remove_duplicates(pd.concat(pieces, ignore_index=True)) if pieces else gpd.GeoDataFrame(geometry=[], crs=WGS84)
    logger.info("%s after place query: %d valid rows", label, len(collected))

    if len(collected) < TARGET_COUNT:
        west, south, east, north = geocode_bbox(PLACE)

        center_x = (west + east) / 2
        center_y = (south + north) / 2
        half_width = max((east - west) / 2, 0.0001)
        half_height = max((north - south) / 2, 0.0001)

        for step in range(1, MAX_EXPANSION_STEPS + 1):
            factor = EXPANSION_GROWTH ** step
            w = center_x - half_width * factor
            e = center_x + half_width * factor
            s = center_y - half_height * factor
            n = center_y + half_height * factor

            logger.info("%s bbox expansion %d/%d", label, step, MAX_EXPANSION_STEPS)

            try:
                raw = get_features_from_bbox(w, s, e, n, tags)
                logger.info("%s bbox query returned %d raw rows", label, len(raw))
            except Exception as exc:
                logger.warning("%s bbox query failed at step %d: %s", label, step, exc)
                continue

            raw = flatten_osm_index(raw)
            clean = keep_good_geometries(raw, allowed_types, logger)

            collected = remove_duplicates(
                pd.concat([collected, clean], ignore_index=True)
            )

            logger.info("%s accumulated %d valid rows", label, len(collected))

            if len(collected) >= TARGET_COUNT:
                break

    if len(collected) < TARGET_COUNT:
        raise ValueError(
            f"{label}: only found {len(collected)} valid features after expansion"
        )

    if "osm_id" in collected.columns:
        collected = collected.sort_values("osm_id", kind="mergesort")

    collected = collected.head(TARGET_COUNT).reset_index(drop=True)
    collected["benchmark_id"] = [f"{source_type}_{i:04d}" for i in range(1, TARGET_COUNT + 1)]
    collected["source_type"] = source_type
    collected["geometry_type"] = collected.geometry.geom_type.astype(str)

    check_geometry_contract(collected, allowed_types, label)

    return gpd.GeoDataFrame(collected, geometry="geometry", crs=WGS84)


# Output

def add_centroid_columns(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:

    out = gdf.copy()

    centroid_m = out.to_crs(METRIC_CRS).geometry.centroid
    centroid_ll = gpd.GeoSeries(centroid_m, crs=METRIC_CRS).to_crs(WGS84)

    out["centroid_latitude"] = centroid_ll.y.values
    out["centroid_longitude"] = centroid_ll.x.values

    return out


def make_json_safe(value):
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except Exception:
        pass

    if isinstance(value, (str, int, float, bool)):
        return value

    return json.dumps(value, ensure_ascii=False, default=str)


def make_tags_json(row: pd.Series) -> str:
    """Store extra OSM columns compactly in one CSV field."""
    skip = {
        "benchmark_id",
        "source_type",
        "osm_id",
        "osm_element_type",
        "osm_numeric_id",
        "geometry_type",
        "centroid_latitude",
        "centroid_longitude",
        "geometry",
        "name",
        "element",
        "id",
        "osmid",
    }

    tags = {}
    for col, value in row.items():
        if col in skip:
            continue
        safe_value = make_json_safe(value)
        if safe_value is not None:
            tags[col] = safe_value

    return json.dumps(tags, ensure_ascii=False, separators=(",", ":"))


def save_outputs(
    gdf: gpd.GeoDataFrame,
    label: str,
    geojson_path: Path,
    csv_path: Path,
    logger: logging.Logger,
) -> None:

    out = gdf.copy()

    for col in ["osm_id", "osm_element_type", "name"]:
        if col not in out.columns:
            out[col] = ""
        out[col] = out[col].fillna("").astype(str)

    # Serialize GeoJSON
    geojson_out = out.copy()
    for col in geojson_out.columns:
        if col == "geometry":
            continue
        if geojson_out[col].dtype == object:
            geojson_out[col] = geojson_out[col].apply(make_json_safe)

    geojson_out.to_file(geojson_path, driver="GeoJSON")
    logger.info("Saved %s GeoJSON: %s", label, geojson_path)

    csv_ready = add_centroid_columns(out)

    csv_df = pd.DataFrame({
        "benchmark_id": csv_ready["benchmark_id"],
        "source_type": csv_ready["source_type"],
        "osm_id": csv_ready["osm_id"],
        "osm_element_type": csv_ready["osm_element_type"],
        "geometry_type": csv_ready["geometry_type"],
        "centroid_latitude": csv_ready["centroid_latitude"],
        "centroid_longitude": csv_ready["centroid_longitude"],
        "name": csv_ready["name"],
        "osm_tags": [make_tags_json(row) for _, row in csv_ready.iterrows()],
    })

    csv_df.to_csv(csv_path, index=False)
    logger.info("Saved %s CSV: %s", label, csv_path)


def report(label: str, gdf: gpd.GeoDataFrame, logger: logging.Logger) -> None:
    logger.info("-" * 70)
    logger.info("%s rows: %d", label, len(gdf))
    logger.info("%s geometry types: %s", label, gdf.geometry.geom_type.value_counts().to_dict())
    logger.info("%s memory usage: %.3f MB", label, gdf.memory_usage(deep=True).sum() / (1024 ** 2))

    sample_cols = [c for c in ["benchmark_id", "source_type", "osm_id", "name", "geometry_type"] if c in gdf.columns]
    logger.info("%s sample rows:\n%s", label, gdf[sample_cols].head(3).to_string(index=False))




def main() -> int:
    make_folders()
    logger = start_logger()
    configure_osmnx(logger)

    logger.info("#" * 70)
    logger.info("TASK 1 - OSM raw feature extraction")
    logger.info("Place: %s", PLACE)
    logger.info("Target count per bucket: %d", TARGET_COUNT)
    logger.info("#" * 70)

    specs = [
        ("points", "point", POINT_TAGS, POINT_TYPES, DATA_DIR / "points.geojson", OUTPUT_DIR / "points.csv"),
        ("lines", "line", LINE_TAGS, LINE_TYPES, DATA_DIR / "lines.geojson", OUTPUT_DIR / "lines.csv"),
        ("polygons", "polygon", POLYGON_TAGS, POLYGON_TYPES, DATA_DIR / "polygons.geojson", OUTPUT_DIR / "polygons.csv"),
    ]

    results: dict[str, gpd.GeoDataFrame] = {}

    try:
        for label, source_type, tags, allowed_types, geojson_path, csv_path in specs:
            gdf = collect_features(label, source_type, tags, allowed_types, logger)
            save_outputs(gdf, label, geojson_path, csv_path, logger)
            report(label, gdf, logger)
            results[label] = gdf

        logger.info("=" * 70)
        logger.info("Final counts:")
        logger.info("  points   : %d", len(results["points"]))
        logger.info("  lines    : %d", len(results["lines"]))
        logger.info("  polygons : %d", len(results["polygons"]))
        logger.info("SUCCESS - all three buckets contain exactly 100 valid features.")
        return 0

    except Exception as exc:
        logger.exception("Task 1 failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
