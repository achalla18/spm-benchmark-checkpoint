# Spatial Pattern Matching — Research Benchmark

Pure-Python implementations of three Spatial Pattern Matching (SPM) algorithms,
benchmarked against real OpenStreetMap data (Maryland, São Paulo) and a synthetic
baseline.

---

## Papers implemented

### Paper 1 — ICDE 2018 (MPJ + MSJ)

> Fang, Y., Cheng, R., Luo, S., & Hu, J. (2018).
> **"Spatial Pattern Matching over Large-scale Geo-textual Data."**
> *IEEE International Conference on Data Engineering (ICDE).*

Two algorithms:

- **MPJ** (Multi-Pair Join) — baseline: find candidate object-pairs per edge, then
  backtrack-join across edges in connected-first, ascending-candidate-count order.
- **MSJ** (Multi-Star Join) — adds star-pruning before the join: iterates until
  convergence, removing any object that has no valid partner in at least one
  neighboring edge. Typically prunes 96–99% of candidates on dense patterns,
  often 10× faster than MPJ.

Implementation: `paper1/spm.py`

### Paper 2 — TKDE 2020 (ESPM)

> Chen, Y., Zhao, X., Fang, Y., & Chen, L. (2020).
> **"Efficient Spatial Pattern Matching over Large-Scale Geo-Textual Data."**
> *IEEE Transactions on Knowledge and Data Engineering*, Vol. 32, No. 6.

- **ESPM** — builds an Inverted Linear Quadtree (IL-Quadtree) per keyword. Matching
  proceeds in three steps: n-matches (region-pair filtering level by level),
  e-matches (object-pair candidate filtering from leaf nodes), join (backtracking).
  Designed for disk-based datasets at 10 M+ objects; on smaller in-memory datasets
  MSJ's star-pruning is faster.

Implementation: `paper2/espm.py`

---

## Repository structure

```
paper1/                     ICDE 2018 implementation
  spm.py                    Core: data loading, grid index, MPJ, MSJ
  main.py                   CLI runner (--pattern N --algo mpj|msj|both --max-matches K)
  osmnx_adapter.py          Convert OSM POIs → loc/doc format
  data/UK/                  Fang 2019 UK dataset (real OSM; extract UK.zip)
    loc                     181,964 objects: object_id, longitude, latitude
    doc                     38,304 unique keywords: object_id, keyword1, ...
    pattern                 240 query patterns (1–7 edges each)
  README.md

paper2/                     TKDE 2020 implementation
  espm.py                   Full ESPM (IL-Quadtree, n-match, e-match, join)
  main.py                   CLI runner (--algo espm|msj|mpj|both|all)
  espm_simple/              Alternative cleaner implementation
  README.md

task1/                      OSMnx data pipeline (Monrovia, MD demo)
  task1.py                  Download and export POI features
  task2.py–task5.py         Build point, line, polygon, topology graphs
  requirements.txt
  data/                     Downloaded GeoJSON features
  task*_outputs/            CSV, GraphML, GeoJSON, PNG exports

task2/                      SPMBench graph generator + synthetic benchmark
  spmbench_database_graph.py  Build database graph from OSM or synthetically
  query.py                    Build query graph; sweep-experiment runner
  benchmark.py                Timing benchmark: MPJ vs MSJ vs ESPM (synthetic)
  results/                    Benchmark result .md files

benchmark/                  Synthetic timing sweep (fully-connected DB, 1,000 nodes)
  benchmark.py              Single-size benchmark
  query_size_sweep.py       Q = 20 / 40 / 60, fully-connected query
  db_size_sweep.py          DB = 1,000 / 10,000 / 50,000, fully-connected query
  db_size_50k.py            50,000-node database run
  make_figure.py            Plot generator
  results/                  .md + .json result files + .png figures

benchmark_mesh/             Same sweep, mesh (ring-lattice) query topology
benchmark_scale_free/       Same sweep, scale-free (Barabási-Albert) query topology
benchmark_region2/          Synthetic sweep split by topology subdirectory

benchmark_osm/              Real-OSM benchmark (MAIN EXPERIMENT DIRECTORY)
  common.py                 Shared helpers: data loading, pattern builders,
                            run_one(), run_experiment(), find_findable_query()
  db_shape_sweep.py         Vary database graph shape (fixed Q=20 fully-connected)
  make_figure.py            Six summary figures (region × topology)
  maryland/                 Maryland DC-suburbs real OSM data
    osm_cache.pkl           69,103 POI objects (real OSM; see dataset notes below)
    db_size_sweep.py        DB = 1,000 / 10,000 / 50,000, Q=20 fixed
    query_size_sweep.py     Q = 20 / 40 / 60, DB=1,000 fixed
    results/                .md + .json result files
  brazil/                   São Paulo, Brazil real OSM data
    osm_cache.pkl           94,005 POI objects (real OSM; see dataset notes below)
    db_size_sweep.py        DB = 1,000 / 10,000 / 50,000, Q=20 fixed
    query_size_sweep.py     Q = 20 / 40 / 60, DB=1,000 fixed
    results/                .md + .json result files
  results/                  Six summary figures + summary.md
    summary.md              Full analysis of OSM benchmark findings
    *_figure.png            Six figures (region × topology)
    db_shape_sweep/         Database-shape sweep results (all three regions)

results/                    Synthetic benchmark figures (early experiment)
```

---

## Datasets

| Dataset | Source | Objects | Notes |
|---------|--------|---------|-------|
| UK (Fang 2019) | Real OSM — United Kingdom | 181,964 | Distributed with paper1; used for correctness verification and original paper replication |
| Maryland | Real OSM — DC suburbs, Maryland | 69,103 | Downloaded via OSMnx; stored in `benchmark_osm/maryland/osm_cache.pkl` |
| São Paulo, Brazil | Real OSM — central São Paulo | 94,005 | Downloaded via OSMnx; stored in `benchmark_osm/brazil/osm_cache.pkl` |
| Synthetic | Generated — uniform random placement | up to 50,000 | `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`: lat [51,52], lon [−0.5, 0.5]; keywords assigned round-robin |

**No synthetic dataset is described as OSM data anywhere in this repo.** The Maryland and São Paulo caches are real POI downloads; the synthetic runs are labeled explicitly.

---

## Graph shape: which parameter controls which graph

This is documented here because it is a common source of confusion.

### `run_one()` — query shape only

Used by `maryland/query_size_sweep.py`, `maryland/db_size_sweep.py`,
`brazil/query_size_sweep.py`, `brazil/db_size_sweep.py`.

The `topology` parameter (`fully_connected` / `scale_free` / `mesh`) shapes the
**query pattern only**: which keyword pairs are connected as edges, and with what
edge density (clique vs BA-graph vs ring-lattice).

The database objects are always sampled by keyword frequency (`sample_objects()`),
not by any graph structure. When results from these scripts say "mesh topology"
or "scale-free topology", that label refers to the **query graph**, not the database.

### `run_experiment()` — both graphs independently

Used by `db_shape_sweep.py`.

```python
run_experiment(
    region,         # 'maryland' | 'brazil' | 'synthetic'
    db_size,        # how many objects in the database sample
    db_shape,       # controls DATABASE sampling (sample_by_shape())
    query_size,     # number of query-pattern nodes
    query_shape,    # controls QUERY PATTERN topology
    db_n_labels,    # optional: restrict DB to top-N keyword labels
    query_findability_score,  # optional: min candidate-pair ceiling for query
)
```

- `db_shape` — determines which objects are selected into the database. The source
  pool is stratified by the keyword-pair edges of the chosen shape: `fully_connected`
  draws evenly across all C(k,2) keyword pairs; `mesh` concentrates on ring-lattice
  pairs; `scale_free` concentrates around hub-keyword pairs.
- `query_shape` — determines the query pattern topology, independently of `db_shape`.

The two parameters are fully independent; every combination is valid.

### Summary table

| Script | DB shape varied? | Query shape varied? |
|--------|-----------------|---------------------|
| `query_size_sweep.py` | No (frequency-stratified) | Yes |
| `db_size_sweep.py` | No (frequency-stratified) | Yes |
| `db_shape_sweep.py` | **Yes** | Fixed (fully_connected) |
| `run_experiment()` | Yes | Yes |

---

## Quick start

### Paper 1 — UK dataset

```bash
cd paper1
unzip UK.zip -d data/

# Run MSJ on pattern 0 (default, up to 20 matches)
python main.py --pattern 0 --max-matches 20

# Compare MPJ vs MSJ on a denser pattern
python main.py --pattern 140 --algo both --max-matches 100

# Unlimited matches (no cap)
python main.py --pattern 140 --algo msj --max-matches 0
```

### Paper 2 — ESPM

```bash
cd paper2

# ESPM on pattern 140
python main.py --pattern 140 --algo espm

# Full three-way comparison: ESPM, MSJ, MPJ
python main.py --pattern 140 --algo all
```

### OSM benchmark (real data)

```bash
# Query-size sweep: Maryland, all three topologies
python benchmark_osm/maryland/query_size_sweep.py

# Database-size sweep: Brazil, all three topologies
python benchmark_osm/brazil/db_size_sweep.py

# Database-shape sweep: all three regions
python benchmark_osm/db_shape_sweep.py

# Regenerate six summary figures
python benchmark_osm/make_figure.py
```

### Synthetic benchmark

```bash
# Query-size sweep: 20 / 40 / 60 nodes, fully-connected topology
python benchmark/query_size_sweep.py

# Database-size sweep
python benchmark/db_size_sweep.py
```

---

## Key findings (OSM benchmark)

Full analysis: [`benchmark_osm/results/summary.md`](benchmark_osm/results/summary.md)

- **MSJ is the last algorithm standing at small-to-medium scale.** On both Maryland
  and São Paulo at DB=1,000 and DB=10,000, MPJ and ESPM both exceed their timeouts
  while MSJ finishes.
- **At DB=50,000 every algorithm fails.** MSJ times out (30 min cap) in both regions
  across all three query topologies. This is the first size point where MSJ has ever
  failed — replicated independently in two unrelated real-world datasets, confirming
  it is a structural property of real OSM POI clustering, not a regional artifact.
- **Spatial clustering drives super-linear candidate blowup.** Real OSM POIs
  concentrate geographically (transit corridors, commercial strips), causing
  candidate-pair counts to grow far faster than under uniform-random placement.
  Maryland's `parking–platform` pair reaches 635,922 candidate pairs at DB=50,000
  (vs ~100 at DB=1,000); São Paulo's `platform–stop_position` pair reaches 628,161.
- **ESPM's obj/kw sensitivity is a necessary but not sufficient predictor.** Brazil's
  query-size sweep at DB=1,000 completes in under 5 s for every cell (27 runs) because
  the `platform–stop_position` edge acts as a structural dead end at small sample
  sizes (12–61 candidate pairs), short-circuiting all three algorithms before the
  expensive join.

---

## Algorithm design notes

All three algorithms operate on the same input format:

```python
objects  = {oid: {"lon": float, "lat": float, "keywords": set[str]}}
pattern  = [{"keyword_a": str, "keyword_b": str,
             "lower": float, "upper": float,
             "flag1": bool, "flag2": bool}, ...]
```

Edge flags:
- `flag1=False, flag2=False` → mutual inclusion: both endpoints must be within
  `[lower, upper]` degrees of each other.
- `flag1=True, flag2=False` → vi excludes vj: no object with keyword_b may lie
  within `lower` of the matched object for keyword_a.
- `flag1=False, flag2=True` → vj excludes vi (reverse direction).
- `flag1=True, flag2=True` → mutual exclusion.

**MPJ** (paper1/spm.py `run_pattern`): join order = connected-first, then
ascending candidate-pair count (Section III.B of the ICDE 2018 paper). Applies
bounded-pattern tightening (Floyd-Warshall on upper bounds + iterative lower
bounds) before building candidate lists.

**MSJ** (paper1/spm.py `run_msj`): same join order as MPJ, but runs star-pruning
to convergence first. Each iteration removes any object that lacks at least one
valid partner in every neighboring edge; on dense patterns this cuts 96–99% of
candidates in a single pass, making the subsequent join much smaller.

**ESPM** (paper2/espm.py `run_espm`): builds one IL-Quadtree per keyword
(split_thresh and lmin/lmax parameters scale with dataset size — see
`common.get_ilq_params()`). N-match phase filters node-pairs level by level;
e-match phase filters object-pairs from leaf n-matches; join uses the same
connected-order backtracking as MPJ/MSJ.

Timing in all benchmark scripts **excludes** index build time (inverted index,
grid, IL-Quadtree) and measures only the algorithm's search time.

---

## Experimental setup

| Property | Value |
|----------|-------|
| Machine | Dell Inspiron 16 5640 (2025) |
| OS | Windows 11 Home, version 10.0.26200 |
| RAM | 16 GB |
| CPU | Intel Core Ultra (Meteor Lake generation) |
| BIOS | version 1.19.0 |
| Runtime | CPython 3.13 |
| All experiments | run locally on the above hardware |
| OSM timeout (MSJ) | 1,800 s (30 min) |
| MPJ timeout | 300 s (5 min) |
| ESPM timeout | 120 s (2 min) |
| Max matches returned | 10 per algorithm (use --max-matches 0 for unlimited) |
| Distance metric | Euclidean degrees (UPPER_DEG = 0.02 deg ≈ 2 km) |

---

## Graph-building methodology

### OSM data pipeline

1. **Download**: `osmnx.features_from_place(location, tags)` pulls POI features
   for point objects (amenity, shop, tourism, leisure tags), line objects (highway,
   waterway), and polygon objects (building, landuse, leisure).
2. **Geometry reduction**: lines and polygons are reduced to their centroid point so
   every object has a single (lon, lat) coordinate. Full geometry can be preserved
   in future work.
3. **Label assignment**: each object's OSM class is the first non-null key=value pair
   from the tag hierarchy (`amenity`, `shop`, `tourism`, `leisure`, `highway`,
   `waterway`, `building`, `landuse`). Objects with no recognizable tag are dropped.
4. **Sampling**: for a requested database size N, objects are sampled by keyword
   frequency using `sample_objects()` — stratified so each of the top-k keywords
   gets at least N/k objects before filling remaining slots randomly.
5. **Database shape sampling**: when `db_shape` is specified in `run_experiment()`,
   `sample_by_shape()` first assigns each object to the first shape-pattern edge
   `(ka, kb)` whose both keywords appear in that object. The DB sample is drawn to
   represent each edge proportionally, with remaining slots filled from single-keyword
   buckets and unmatched objects.
6. **Query pattern**: the top-Q most frequent keywords in the sampled database become
   the query nodes; edges are wired by the chosen `query_shape` topology. If
   `query_findability_score` is set, `find_findable_query()` searches among keyword
   orderings for a pattern with an estimated match ceiling at or above the target.

### Graph shapes

| Shape | DB sampling (sample_by_shape) | Query pattern (build_shape_pattern) |
|-------|-------------------------------|-------------------------------------|
| `fully_connected` | Objects drawn evenly across all C(k,2) keyword pairs | Fully connected clique: C(Q,2) edges |
| `mesh` | Objects concentrated on k=4 ring-lattice keyword pairs | Ring-lattice circulant: each node connects to 2 neighbors per side |
| `scale_free` | Objects concentrated around hub-keyword pairs (top-frequency keywords act as hubs) | Barabási-Albert graph: m=2 preferential attachment |

The same keyword pool is used for all three shape variants on a fixed database, so
the node set can be compared across shapes directly.

### Match cap and timing disclosure

All benchmark scripts use `MAX_MATCHES = 10`. Algorithms stop once they find 10
matches. Runs where the cap was hit are marked `(cap)` in result tables; they
completed early and do not represent the full join cost. For experiments meant to
measure total join time rather than time-to-first-N-matches, set `max_matches=0` in
`_execute_algorithms()` or pass `--max-matches 0` to the paper1/paper2 CLI.

---

## Dependencies

Core algorithms (`paper1/`, `paper2/`): **Python 3.9+ standard library only.**

OSMnx pipeline and benchmarks:
```
osmnx
networkx
geopandas
pandas
shapely
matplotlib
plotnine
```
