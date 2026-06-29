# Sync Status — for Nicole meeting

_Last updated: 2026-06-19_

---

## 1. What the repo currently contains

Three algorithms implemented:
- **MPJ** (Multi-Pair Join, ICDE 2018) — `paper1/spm.py`
- **MSJ** (Multi-Star Join, ICDE 2018) — `paper1/spm.py`
- **ESPM** (IL-Quadtree, TKDE 2020) — `paper2/espm.py`

Three regions with real OSM data:
- **Maryland** (DC suburbs) — 69,103 POI objects in `benchmark_osm/maryland/osm_cache.pkl`
- **São Paulo, Brazil** — 94,005 POI objects in `benchmark_osm/brazil/osm_cache.pkl`
- **Synthetic** — uniform-random point placement, lat [38,39] × lon [−77,−76]

Experiments completed:
- Query-size sweep: Q = 20, 40, 60 × 3 topologies × 2 real regions
- Database-size sweep: DB = 1,000, 10,000, 50,000 × 3 topologies × 2 real regions
- Database-shape sweep: 3 DB shapes × 3 regions (Maryland, Brazil, synthetic), fixed Q=20

---

## 2. Which parameter controls which graph

**For query_size_sweep.py / db_size_sweep.py** (most of the experiment tables):
- `topology` parameter → **query graph only**
- Database objects sampled by keyword frequency (no graph structure imposed)

**For db_shape_sweep.py / run_experiment()**:
- `db_shape` → **database sampling** (which objects are selected, stratified by keyword pairs of that shape)
- `query_shape` → **query pattern topology** (independent of db_shape)

See `benchmark_osm/common.py` top-of-file comment for the full design note.

---

## 3. Data: real OSM vs synthetic

| Dataset | Type | Source |
|---------|------|--------|
| UK (paper1/data/UK/) | Real OSM | United Kingdom, Fang 2019 |
| Maryland | Real OSM | DC suburbs, downloaded via OSMnx |
| São Paulo | Real OSM | Central São Paulo, downloaded via OSMnx |
| Synthetic | Synthetic | Uniform random placement, NOT real OSM |

Synthetic data is used in `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, and the `synthetic` region in `db_shape_sweep.py`.

---

## 4. Experiments complete

| Experiment axis | Done? | Script |
|-----------------|-------|--------|
| Q = 20/40/60 (Maryland) | ✓ | `benchmark_osm/maryland/query_size_sweep.py` |
| Q = 20/40/60 (Brazil) | ✓ | `benchmark_osm/brazil/query_size_sweep.py` |
| DB = 1K/10K/50K (Maryland) | ✓ | `benchmark_osm/maryland/db_size_sweep.py` |
| DB = 1K/10K/50K (Brazil) | ✓ | `benchmark_osm/brazil/db_size_sweep.py` |
| DB shape sweep (all 3 regions) | ✓ | `benchmark_osm/db_shape_sweep.py` |
| Synthetic Q-size sweep, FC | ✓ | `benchmark/query_size_sweep.py` |
| Synthetic DB-size sweep, FC | ✓ | `benchmark/db_size_sweep.py` |
| Synthetic sweeps, mesh | ✓ | `benchmark_mesh/` |
| Synthetic sweeps, scale-free | ✓ | `benchmark_scale_free/` |

Still to do:
- Q = 10, 80, 100 (if Nicole wants wider query-size range)
- DB = 100K, 1M (would require expanded OSM downloads or synthetic data)
- QQESPM implementation (algorithm not yet added)

---

## 5. Match cap

All benchmark scripts use `MAX_MATCHES = 10`. Runs that hit the cap are marked
`(cap)` in result tables. For the final paper, if we want total join time (not
time-to-first-N-matches), change `MAX_MATCHES = 0` in `benchmark_osm/common.py`.

---

## 6. Key findings (one-sentence each)

- MSJ is the fastest algorithm at DB=1K and DB=10K across both real-data regions
  and all three topologies.
- At DB=50,000, every algorithm times out in both Maryland and São Paulo — this was
  confirmed independently in two unrelated real-world datasets.
- The collapse at 50K is caused by super-linear candidate-pair growth driven by
  geographic clustering of real OSM POIs (transit corridors, parking complexes).
- Brazil's query-size sweep (DB=1K) completes in under 5 s for all 27 runs because
  the `platform–stop_position` edge acts as a structural dead end at small samples.

---

## 7. What's still needed (priority order)

1. **Decide match cap for final paper** — change `MAX_MATCHES = 0` if needed
2. **QQESPM** — find the paper, implement under `paper3/` or `src/`
3. **Extend query/DB size range** — Q=10/80/100, DB=100K/1M if required
4. **Line and region objects** — currently only point objects in benchmarks
5. **Topological constraints** — currently only metric distance edges
6. **Plot titles** — confirm Nicole's current preference for figure labels

---

## 8. Hardware used for all experiments

Dell Inspiron 16 5640 (2025), Windows 11 Home, 16 GB RAM, Intel Core Ultra (Meteor
Lake), BIOS 1.19.0, CPython 3.13. All experiments run locally on this machine.
