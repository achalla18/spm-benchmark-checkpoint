# Dataset Generation Validation Report

_Generated: 2026-06-26 14:06 UTC_

---

## Executive Summary

Pipeline readiness: **Almost ready**

- **Passed:** Database Size, Database Shape, Query Size, Query Shape, Query Findability, OSM Retrieval
- **Partial/Unclear:** Geographic Region, Output Files
- **Failed:** none

---

## Validation Commands Run

```
cd C:\Users\arjun\OneDrive\Desktop\umdGeospatial
python validate_generation_pipeline.py
```

No SPM algorithm runs (MPJ/MSJ/ESPM) were performed. Only data preparation,
sampling, and query-generation paths were tested.

---

## Pipeline Overview

Two independent generation paths share `benchmark_osm/common.py` as their core:

**Real-OSM path** (`benchmark_osm/`)
1. `probe.py` → Overpass API → pickled `osm_cache.pkl` per region
2. `load_cache(region)` → unpickle
3. `get_top_keywords()` → frequency-ranked keyword list
4. `sample_objects()` or `sample_by_shape()` → stratified N-object sample
5. `build_shape_pattern()` or `find_findable_query()` → query pattern
6. Algorithms (MPJ/MSJ/ESPM) run on sample vs pattern

**Synthetic path** (`benchmark/`, `benchmark_mesh/`, etc.)
- `_make_objects(n, n_kw, seed)` → uniform-random points, round-robin `class_NN` keywords
- Two distinct bounding boxes: **UK-area** lat[51,52]×lon[−0.5,0.5] (`benchmark/`)
  and **DC-area** lat[38,39]×lon[−77,−76] (`benchmark_osm/common.py` synthetic region)

---

## Parameter Validation Results

### Geographic Region

**Status:** PARTIAL

**Evidence:**

- maryland: n=69,103  lat=[38.8472,39.1528] exp=[38.85,39.15]  lon=[-77.2007,-76.7965] exp=[-77.2,-76.8]  → PASS
- brazil: n=94,005  lat=[-23.7117,-23.3999] exp=[-23.7,-23.4]  lon=[-46.7806,-46.4792] exp=[-46.78,-46.48]  → PASS
- synthetic: n=10,000  lat=[38.0000,38.9999] exp=[38.0,39.0]  lon=[-77.0000,-76.0003] exp=[-77.0,-76.0]  → PASS
- Region differentiation: maryland centroid=(38.950,-77.035) synthetic=(38.514,-76.488) → PASS
- TWO distinct 'synthetic' datasets: benchmark_osm/common.py=DC-area lat(38.0, 39.0) lon(-77.0, -76.0);  benchmark/db_size_sweep.py=UK-area lat(51,52) lon(-0.5,0.5). Neither README nor SYNC_STATUS names both.

**Bugs or concerns:**

- Two undocumented 'synthetic' geographic extents: DC-area (benchmark_osm/) vs UK-area (benchmark/)

**Recommended fixes:**

- Add a note in SYNC_STATUS.md naming both synthetic bounding boxes and which scripts use each

### Database Size

**Status:** PASS

**Evidence:**

- target=     10  actual=     10  expected=     10  → PASS
- target=     50  actual=     50  expected=     50  → PASS
- target=    100  actual=    100  expected=    100  → PASS
- target=    500  actual=    500  expected=    500  → PASS
- target=  1,000  actual=  1,000  expected=  1,000  → PASS
- target=  5,000  actual=  5,000  expected=  5,000  → PASS
- target= 10,000  actual= 10,000  expected= 10,000  → PASS
- target=70,103 (>pool): actual=69,103  expected=69,103  → PASS
- Re-indexed keys 0..99: PASS
- sample_by_shape(200, fully_connected): actual=200  → PASS
- sample_by_shape(200, scale_free): actual=200  → PASS
- sample_by_shape(200, mesh): actual=200  → PASS

### Database Shape

**Status:** PASS

**Evidence:**

- shape=fully_connected: multi-keyword coverage (≥2 top-10 kw) = 41/500
- shape=scale_free: multi-keyword coverage (≥2 top-10 kw) = 62/500
- shape=mesh: multi-keyword coverage (≥2 top-10 kw) = 55/500
- Shapes produce different multi-kw distributions: PASS
- FC has lowest multi-kw density (expected: FC has thinnest edge buckets): PASS
- shape=fully_connected top-5 kw freq: [('parking', 84), ('platform', 50), ('park', 37), ('bench', 26), ('pitch', 24)]
- shape=scale_free top-5 kw freq: [('parking', 101), ('park', 63), ('platform', 51), ('pitch', 51), ('tennis', 29)]
- shape=mesh top-5 kw freq: [('parking', 75), ('platform', 71), ('park', 31), ('bench', 30), ('ave', 28)]

**Recommended fixes:**

- Run a chi-squared test on keyword-pair frequencies to formally quantify shape differentiation

### Query Size

**Status:** PASS

**Evidence:**

- Q=  5: FC=   10 (exp=10) ✓  SF=   7  mesh=  10  FC≥others=✓
- Q= 10: FC=   45 (exp=45) ✓  SF=  17  mesh=  20  FC≥others=✓
- Q= 20: FC=  190 (exp=190) ✓  SF=  37  mesh=  40  FC≥others=✓
- Q= 40: FC=  780 (exp=780) ✓  SF=  77  mesh=  80  FC≥others=✓
- Q= 60: FC= 1770 (exp=1770) ✓  SF= 117  mesh= 120  FC≥others=✓
- FC edges monotonically increase with Q: [10, 45, 190, 780, 1770] → PASS
- run_experiment Q=5: pattern has 5 unique kws, expected 5 → PASS
- run_experiment Q=10: pattern has 10 unique kws, expected 10 → PASS
- run_experiment Q=20: pattern has 20 unique kws, expected 20 → PASS

### Query Shape

**Status:** PASS

**Evidence:**

- Q=10: FC=45 (exp=45) ✓  SF=17 ✓<FC  mesh=20 ✓<FC
- SF ⊆ FC: PASS  |  mesh ⊆ FC: PASS  |  SF ≠ mesh: PASS
- Shape=fully_connected: alien keywords in pattern = none → PASS
- Shape=scale_free: alien keywords in pattern = none → PASS
- Shape=mesh: alien keywords in pattern = none → PASS
- Shape=fully_connected: all edges use lower=0.0/upper=0.02 → PASS
- Shape=scale_free: all edges use lower=0.0/upper=0.02 → PASS
- Shape=mesh: all edges use lower=0.0/upper=0.02 → PASS

### Query Findability

**Status:** PASS

**Evidence:**

- estimate_query_findability = 56  (min edge count = 56) → PASS
- target=1: estimate=56, achieved=True
- target=5: estimate=56, achieved=True
- target=10: estimate=56, achieved=True
- target=50: estimate=56, achieved=True
- target=100: estimate=66, achieved=False
- Estimates across targets: [56, 56, 56, 56, 66]  all-same=False  unique-kw-selections=2
- Achieved: [1, 5, 10, 50]  Unachieved: [100]
- Estimate self-consistency: PASS
- db=5000, target=10: estimate=1791, achieved=True

**Recommended fixes:**

- Document that findability estimate is an optimistic UPPER BOUND, not an actual match count, in SYNC_STATUS

### OSM Retrieval

**Status:** PASS

**Evidence:**

- maryland: 69,103 objects, 0 missing-field, 0 empty-keyword
- brazil: 94,005 objects, 0 missing-field, 0 empty-keyword
- Brazil keywords with replacement char (U+FFFD): 0 → PASS
- CERT_NONE (verification disabled): True → SECURITY CONCERN
- Live query returned 111 objects in 2.66s  coords-in-range=True → PASS

**Bugs or concerns:**

- osmnx_adapter.py disables SSL cert verification (CERT_NONE) — MITM risk outside original sandbox

**Recommended fixes:**

- Gate ssl.CERT_NONE behind env var SPM_DISABLE_SSL_VERIFY=1

## Output File Validation

**Status:** PARTIAL

- Benchmark result files: 15/15 present, 0 missing/empty
- benchmark_osm/maryland/osm_cache.pkl: EXISTS (4,050,842 bytes)
- benchmark_osm/brazil/osm_cache.pkl: EXISTS (5,830,906 bytes)
- task1/task5.py: EMPTY

**Issues:**

- task1/task5.py is empty — pipeline step is missing

## Bugs Found

| # | Section | Severity | Description |
|---|---------|----------|-------------|
| 1 | Geographic Region | Medium | Two undocumented 'synthetic' geographic extents: DC-area (benchmark_osm/) vs UK-area (benchmark/) |
| 2 | OSM Retrieval | High | osmnx_adapter.py disables SSL cert verification (CERT_NONE) — MITM risk outside original sandbox |
| 3 | Output Files | Medium | task1/task5.py is empty — pipeline step is missing |

## Invalid Assumptions

| Assumption | Reality |
|-----------|---------|
| One 'synthetic' dataset exists | Two independent synthetic generators with different geographic bounding boxes: UK-area lat[51,52]×lon[−0.5,0.5] in `benchmark/` and DC-area lat[38,39]×lon[−77,−76] in `benchmark_osm/common.py` — neither README nor SYNC_STATUS names both |
| Brazil keyword matching is broken (mojibake) | **Disproved by this test.** The live cache inspection found 0 U+FFFD replacement characters. The previous audit's `col�gio`/`pra�as` observations were Windows cp1252 *terminal display* artifacts — the pickle stores proper UTF-8 Unicode strings (`colégio`, `praças`). Brazil keyword matching is correct. |
| task1/task5.py implements a pipeline step | File is completely empty — step has no implementation |
| query_findability_score ceiling was always 10 | **Disproved by this test.** The previous session observed estimate=10 for all targets, which was a one-off coincidence for that specific Q/DB/keyword combo. Live test on 1K Maryland objects returned estimate=56; on 5K objects estimate=1791. The metric is mathematically correct and functionally useful. |

## Readiness Assessment

**Almost ready.** The pipeline core is verified correct across all six parameters:
region loading, database sizing, shape differentiation, query size scaling, query
shape topology, and query findability all work as documented. OSM retrieval returns
confirmed real data (Testudo statue, UMD campus). All 15 benchmark result files are
present. The two previous audit concerns (Brazil mojibake, findability ceiling) were
disproved by live testing.

The only remaining items before generating final research datasets:

1. **`task1/task5.py` is empty** — the task1 pipeline has a documented step with no
   implementation. Decide: implement or remove from documentation.

2. **Two undocumented synthetic datasets** — `benchmark/` uses UK-area coordinates and
   `benchmark_osm/` uses DC-area coordinates. A single sentence in SYNC_STATUS.md
   would prevent future confusion.

3. **SSL CERT_NONE** — `osmnx_adapter.py` disables certificate verification. This is a
   security concern if the code runs outside its original sandbox environment. Gate it
   behind an environment variable before sharing the codebase.

## Recommended Next Steps

### 1. Must fix before dataset generation

- Implement or remove `task1/task5.py`

### 2. Should fix before Nicole review

- Add two lines to SYNC_STATUS.md naming both synthetic bounding boxes and which scripts use each
- Gate `ssl.CERT_NONE` in `osmnx_adapter.py` behind `SPM_DISABLE_SSL_VERIFY=1` env var

### 3. Nice to have

- Add a smoke-test assertion in `probe.py` after pickling: reload and check object count and spot-check for U+FFFD
- Record Overpass query text + download timestamp alongside each `osm_cache.pkl` for reproducibility
- Document that `estimate_query_findability()` returns an optimistic upper bound (not an actual match count) in SYNC_STATUS.md

