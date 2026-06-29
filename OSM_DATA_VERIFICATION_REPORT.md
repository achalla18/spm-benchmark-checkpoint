# OSM Data Verification Report

## Summary

This repository uses **both real and synthetic data**, but they are kept in clearly separate code paths and are not mixed or mislabeled:

- **Real OpenStreetMap data** is downloaded live from the public **Overpass API** (`overpass-api.de`) by `paper1/osmnx_adapter.py`, `benchmark_osm/probe.py`, and `task1/task1.py` (via the `osmnx` library). This was verified live during this investigation (see Evidence below) and via inspection of on-disk cache files.
- **Synthetic data** exists in a deliberately separate set of files (`benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, `benchmark_region2/`, and `_generate_synthetic_objects()` inside `benchmark_osm/common.py`) used for algorithm-scaling experiments where uniform random points are explicitly the desired input — these are not presented as OSM data anywhere in the code or output.

No function was found that fakes data while claiming to be "real OSM." No hardcoded fake OSM-like records were found.

## Files Investigated

| File | Role |
|---|---|
| `paper1/osmnx_adapter.py` | Core Overpass client. Builds Overpass QL queries (point+radius or bbox), POSTs them via `urllib.request`, parses JSON, converts OSM tags → keyword sets. Also has `save_fang_format()` (cache to disk) and `verify_matches()` (constraint checker). |
| `benchmark_osm/probe.py` | One-time data acquisition script. Calls `load_osm_objects(bbox=...)` from `osmnx_adapter.py` for two real-world bounding boxes (Maryland DC suburbs, central São Paulo), pickles the result to `osm_cache.pkl`. |
| `benchmark_osm/common.py` | Loads the cached pickles (`load_cache()`/`load_region_objects()`) for benchmark runs. Also contains `_generate_synthetic_objects()` — a clearly-named, separate synthetic generator used only when `region == "synthetic"`. |
| `benchmark_osm/maryland/`, `benchmark_osm/brazil/` | Contain the actual cached Overpass results (`osm_cache.pkl`, ~4–6 MB each) plus the sweep scripts that consume them. |
| `task1/task1.py` | Uses `osmnx.features.features_from_place()` / `features_from_bbox()` (osmnx, which itself wraps Overpass) to pull 100 points/lines/polygons for "Monrovia, Maryland, USA" and writes GeoJSON/CSV. |
| `task1/task2.py`, `task1/task3.py` | Use `osmnx` (`ox.features_from_place`, `ox.distance.add_edge_lengths`, `ox.bearing.add_edge_bearings`) for graph-building on top of the task1 output; `random.Random(42)` is used only for sampling/selection among already-real features, not for generating fake geometry. |
| `task2/spmbench_database_graph.py`, `task2/query.py` | Build NetworkX graphs from real osmnx features (`generate_database_graph(location=...)`); `query.py`'s `generate_query_graph()` samples a small pattern graph from an existing (real) database graph — it does not invent new geometry. |
| `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, `benchmark_region2/` | Pure synthetic benchmarks (uniform-random points, no Overpass/osmnx imports anywhere in these directories). Used to compare algorithm scaling against the real-OSM benchmarks, not to imitate OSM. |
| `paper1/cache/` | Small JSON files (mostly 258 bytes, a few larger), cache of past Overpass query responses keyed by query hash — reused to avoid re-downloading identical queries. |

## Current Data Flow

1. **Acquisition** — `probe.py` or `task1.py` issues a request:
   - `probe.py` → `osmnx_adapter.load_osm_objects(bbox=...)` → builds an Overpass QL query over a bounding box → POSTs to `https://overpass-api.de/api/interpreter` via `urllib.request` → parses returned JSON `elements`.
   - `task1.py` → `osmnx.features.features_from_place()` / `features_from_bbox()` → osmnx internally builds the Overpass query and bounding box, sends the HTTP request, and returns a GeoDataFrame.
2. **Conversion** — Raw OSM elements/tags are converted to a simple object dict (`osmnx_adapter`) or GeoDataFrame (`task1.py`), preserving OSM id, tags, lon/lat (or full geometry for task1).
3. **Caching** — `probe.py` pickles the result once per region to `osm_cache.pkl`; later benchmark runs (`common.py: load_cache()`) read the cache instead of re-querying. `osmnx_adapter.save_fang_format()` offers an additional cache form. `paper1/cache/*.json` caches individual Overpass responses by query hash.
4. **Consumption** — `benchmark_osm/common.py` samples/stratifies the cached real objects (`sample_objects`, `sample_by_shape`) and runs the MPJ/MSJ/ESPM spatial pattern-matching algorithms against them.
5. **Synthetic comparison path (separate)** — `common.py: _generate_synthetic_objects()` and the standalone `benchmark*/` directories generate uniform-random points with synthetic `class_NN` keywords for scaling experiments; this path never touches Overpass/osmnx and is never written into the `osm_cache.pkl` files.

## Real vs Synthetic Data

**Real (Overpass/osmnx-sourced):**
- `benchmark_osm/maryland/osm_cache.pkl` — 69,103 objects, DC-suburbs bbox `(38.85, -77.20, 39.15, -76.80)`
- `benchmark_osm/brazil/osm_cache.pkl` — 94,005 objects, central São Paulo bbox `(-23.70, -46.78, -23.40, -46.48)` (plus a `_portoalegre_backup.pkl`)
- `paper1/cache/*.json` — cached individual Overpass responses
- `task1/data/*.geojson`, `task1/task1_outputs/*.csv` — real osmnx pulls for Monrovia, MD (not independently re-verified live in this session, but the code path is identical to the verified one)

**Synthetic (explicitly, by design):**
- `benchmark_osm/common.py: _generate_synthetic_objects()` — only invoked when `region="synthetic"`, uses `random.uniform` over a 1°×1° box with `class_00`..`class_99` keywords
- `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, `benchmark_region2/` — entirely synthetic, uniform-random node placement, used for pure algorithm-scaling comparisons

No file mixes the two without labeling, and no function name overstates what it does (e.g., `_generate_synthetic_objects` is honestly named).

## Overpass API Usage

- **Direct calls:** Yes — `paper1/osmnx_adapter.py` builds raw Overpass QL and POSTs directly to `https://overpass-api.de/api/interpreter` using stdlib `urllib.request` (the code comments explain this is because `requests`/`osmnx` failed in that original sandbox due to a proxy issue; in the current environment, both this script and `osmnx` itself worked).
- **Indirect calls:** Yes — `task1.py`/`task2.py`/`task3.py` and `task2/spmbench_database_graph.py` use `osmnx`, which internally calls Overpass for `features_from_place`/`features_from_bbox`.
- **API key:** No — Overpass's public instance requires no authentication/API key. No credentials, tokens, or secrets were found anywhere in the OSM-related code.
- **Bounding box construction:** Yes — both bbox-based (`probe.py`, explicit tuples) and point+radius-based (`osmnx_adapter.load_osm_objects(point=..., radius_m=...)`) queries are supported; `task1.py` also derives a bbox via `osmnx.geocode_to_gdf()` and expands it iteratively if too few features are found.
- **Real tags/features queried:** Yes — `amenity`, `shop`, `tourism`, `leisure`, `historic`, `building`, `landuse`, `natural`, `highway`, `waterway`, etc. — standard OSM tag keys.
- **Caching:** Yes — pickled per-region caches (`osm_cache.pkl`), per-query JSON caches (`paper1/cache/`), and osmnx's own built-in cache folder (`task1.py: ox.settings.cache_folder`).

## Evidence

Live verification run during this investigation (`paper1/osmnx_adapter.py`, point query, 300 m radius around 38.9869, -76.9426 — UMD College Park campus):

```
Downloading OSM features for point (38.9869, -76.9426) r=300m...
  Raw elements: 197
  Objects  : 15
  Keywords : 19

--- SAMPLE FEATURES ---
0 Testudo (McKeldin) (artwork) -76.9445694 38.9859711 ['artwork', 'mckeldin', 'testudo']
1 (clock) -76.9425438 38.9859832 ['clock']
2 (parking_entrance) -76.9414411 38.9891667 ['parking_entrance']
3 (fountain) -76.942853 38.9883129 ['fountain']
4 (charging_station) -76.9455048 38.988231 ['charging_station']
5 (bicycle_parking) -76.9425493 38.9884615 ['bicycle_parking']
```

"Testudo (McKeldin)" is the well-known UMD mascot statue outside McKeldin Library — this is unambiguous, verifiable real-world ground truth, not generated text. The request went out over HTTPS to `overpass-api.de` and returned a live JSON payload.

Cache-file spot check (`benchmark_osm/maryland/osm_cache.pkl`, `benchmark_osm/brazil/osm_cache.pkl`), random samples:

```
maryland: 69,103 objects
  lon=-77.0273 lat=38.8959  kw=['harrington', 'hotel']        -> The Harrington Hotel, DC
  lon=-77.0861 lat=38.8916  kw=['2201','blvd','dock','loading_dock','wilson']  -> real Wilson Blvd address
brazil: 94,005 objects
  lon=-46.6316 lat=-23.5458 kw=['costa','fernando','park','pra�a']  -> "Praça Fernando Costa" (UTF-8 mangling typical of raw OSM exports, not generated text)
```

## Problems Found

1. **TLS certificate verification disabled** in `paper1/osmnx_adapter.py` (`_SSL_CTX.verify_mode = ssl.CERT_NONE`). This was a workaround for a specific sandboxed environment's SSL-inspecting proxy and is a security weakness (vulnerable to MITM) if carried into any other environment. It worked fine in the current environment without needing this bypass during the live test above — it can likely be removed or made conditional.
2. **Character encoding bug** — Brazil cache keywords show mangled UTF-8 (`col�gio`, `pra�a` instead of `colégio`, `praça`). This is a real-data integrity issue (likely a Windows `cp1252`/latin-1 decode somewhere instead of UTF-8), not a sign of fake data, but it will corrupt any keyword matching on accented Portuguese names.
3. **No `.env`/credentials found related to OSM** — nothing to redact; Overpass's public endpoint needs no key, so there's no secret-handling gap here.
4. **`task2/query.py: generate_query_graph()`** has an explicit `TODO`/no-op for `target_matches` (planting controlled matches into the database) — not a fake-data issue, just an unfinished feature, clearly marked with a `warnings.warn`.
5. **No retry/backoff differences across scripts** — `osmnx_adapter.py` retries 3x with backoff; `probe.py`/`task1.py` rely on osmnx's own defaults. Not wrong, just inconsistent error-handling robustness between the two acquisition paths.
6. **Synthetic and real code share file names/structure** (`benchmark*/db_size_sweep.py` vs `benchmark_osm/*/db_size_sweep.py`) which makes it easy to run the wrong script by mistake, though each script's own contents are unambiguous about which data source it uses.

## Recommended Next Steps

1. Fix the Brazil cache's mangled UTF-8 (`col�gio`/`pra�a`) — re-download or re-decode that cache with explicit `utf-8` decoding instead of whatever produced the mojibake, since downstream keyword matching on non-ASCII names is currently broken.
2. Remove or gate the `ssl.CERT_NONE` bypass in `osmnx_adapter.py` behind an explicit opt-in (e.g. an env var checked only for the original sandboxed environment), since the live test in this session succeeded without needing it.
3. Add a short header comment/README note to `benchmark_osm/` and `benchmark/` (etc.) directories stating explicitly "real Overpass-sourced data" vs "synthetic" so future readers don't have to grep for `random.uniform` to tell them apart.
4. If reproducibility matters, record the exact Overpass query text and timestamp alongside each `osm_cache.pkl` (currently only the bbox is in code comments, not stored with the pickle itself).
5. Consider re-running `probe.py`/`task1.py` periodically if the analysis depends on current OSM state — both Maryland and Brazil caches were last downloaded in early June; OSM data changes continuously.

---

## Final Answer

- **Real OSM data:** Yes
- **Synthetic data:** Yes (but clearly isolated in separate, honestly-named files/functions — never mixed with or mislabeled as real data)
- **Overpass used:** Yes — both directly (`paper1/osmnx_adapter.py` via raw `urllib` POST) and indirectly (`osmnx` library in `task1.py`/`task2.py`/`task3.py`/`task2/spmbench_database_graph.py`)
- **Main files to fix:** `benchmark_osm/brazil/osm_cache.pkl` (UTF-8 mojibake — needs re-decode/re-download), `paper1/osmnx_adapter.py` (remove/gate the disabled SSL verification)
- **Next coding step:** Re-download or re-decode the Brazil cache with correct UTF-8 handling, then re-run `benchmark_osm/probe.py` to confirm keyword stats (e.g. `pra�a` → `praça`) are clean before trusting any Brazil-region benchmark numbers that depend on name-derived keywords.
