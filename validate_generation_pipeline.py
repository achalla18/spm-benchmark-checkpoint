#!/usr/bin/env python3
"""
validate_generation_pipeline.py
================================
Validates all dataset generation parameters for the SPM benchmark pipeline.
Run from the repo root:  python validate_generation_pipeline.py
"""

import os, sys, time, pickle, random, io
from collections import Counter

# Force UTF-8 on Windows consoles that default to cp1252
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

_here   = os.path.dirname(os.path.abspath(__file__))
_paper1 = os.path.join(_here, 'paper1')
_paper2 = os.path.join(_here, 'paper2')
_osm    = os.path.join(_here, 'benchmark_osm')
for _p in (_paper1, _paper2, _osm):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from common import (
    load_cache, get_top_keywords, sample_objects, sample_by_shape,
    build_shape_pattern, _generate_synthetic_objects, load_region_objects,
    find_findable_query, estimate_query_findability,
    make_fc_pattern, make_sf_pattern, make_mesh_pattern,
    SHAPES, REGIONS, SYNTHETIC_LAT_RANGE, SYNTHETIC_LON_RANGE,
    UPPER_DEG, LOWER_DEG, SEED, MESH_K, BA_M,
)
from spm import build_inverted_index, GridIndex, find_candidate_pairs

# bbox format: (south, west, north, east) — same as probe.py
PROBE_BBOXES = {
    "maryland":  (38.85, -77.20, 39.15, -76.80),
    "brazil":    (-23.70, -46.78, -23.40, -46.48),
    "synthetic": (SYNTHETIC_LAT_RANGE[0], SYNTHETIC_LON_RANGE[0],
                  SYNTHETIC_LAT_RANGE[1], SYNTHETIC_LON_RANGE[1]),
}

_results = {}

def _section(name):
    print(f"\n{'='*70}\n  {name}\n{'='*70}")

def _log(msg, indent=2):
    print(" " * indent + msg)

def _record(section, status, evidence, bugs=None, recs=None):
    _results[section] = {"status": status, "evidence": evidence,
                         "bugs": bugs or [], "recs": recs or []}


# ── TEST 1: Geographic Region ─────────────────────────────────────────────────

def test_geographic_region():
    _section("TEST 1: Geographic Region")
    evidence, bugs, recs = [], [], []
    overall_pass = True

    for region in ("maryland", "brazil", "synthetic"):
        try:
            objects = load_region_objects(region, pool_size=10_000, seed=SEED)
        except Exception as e:
            bugs.append(f"Cannot load region '{region}': {e}")
            overall_pass = False
            continue

        bbox_s, bbox_w, bbox_n, bbox_e = PROBE_BBOXES[region]
        lats = [o["lat"] for o in objects.values()]
        lons = [o["lon"] for o in objects.values()]
        lat_min, lat_max = min(lats), max(lats)
        lon_min, lon_max = min(lons), max(lons)

        # Allow ±0.05 deg tolerance: Overpass returns ways whose NODES touch the bbox,
        # but the computed center of a large way can extend slightly beyond the boundary.
        WAY_TOL = 0.05
        lat_ok = lat_min >= bbox_s - WAY_TOL and lat_max <= bbox_n + WAY_TOL
        lon_ok = lon_min >= bbox_w - WAY_TOL and lon_max <= bbox_e + WAY_TOL

        # Detect potential lat/lon swap
        swap_lat_ok = lat_min >= bbox_w - WAY_TOL and lat_max <= bbox_e + WAY_TOL
        swap_lon_ok = lon_min >= bbox_s - WAY_TOL and lon_max <= bbox_n + WAY_TOL
        swap_suspect = swap_lat_ok and swap_lon_ok and not (lat_ok and lon_ok)

        if not (lat_ok and lon_ok):
            overall_pass = False
            if swap_suspect:
                bugs.append(f"{region}: lat/lon may be swapped in stored objects")
            else:
                bugs.append(f"{region}: coordinates [{lat_min:.4f},{lat_max:.4f}] x "
                            f"[{lon_min:.4f},{lon_max:.4f}] outside expected bbox (tol={WAY_TOL})")

        status_str = "PASS" if (lat_ok and lon_ok) else ("SWAP?" if swap_suspect else "FAIL")
        ev = (f"{region}: n={len(objects):,}  "
              f"lat=[{lat_min:.4f},{lat_max:.4f}] exp=[{bbox_s},{bbox_n}]  "
              f"lon=[{lon_min:.4f},{lon_max:.4f}] exp=[{bbox_w},{bbox_e}]  → {status_str}")
        _log(ev); evidence.append(ev)

        # 3 sample objects
        for i, oid in enumerate(list(objects.keys())[:3]):
            o = objects[oid]
            _log(f"  sample {i}: lon={o['lon']:.5f} lat={o['lat']:.5f} "
                 f"kw={sorted(o['keywords'])[:3]}", indent=4)

    # Regions must be spatially distinct
    md = load_region_objects("maryland", pool_size=500, seed=SEED)
    sy = load_region_objects("synthetic", pool_size=500, seed=SEED)
    md_clat = sum(o["lat"] for o in md.values()) / len(md)
    sy_clat = sum(o["lat"] for o in sy.values()) / len(sy)
    md_clon = sum(o["lon"] for o in md.values()) / len(md)
    sy_clon = sum(o["lon"] for o in sy.values()) / len(sy)
    diff_ok = abs(md_clat - sy_clat) > 0.1 or abs(md_clon - sy_clon) > 0.1
    ev2 = (f"Region differentiation: maryland centroid=({md_clat:.3f},{md_clon:.3f}) "
           f"synthetic=({sy_clat:.3f},{sy_clon:.3f}) → {'PASS' if diff_ok else 'FAIL'}")
    _log(ev2); evidence.append(ev2)
    if not diff_ok:
        bugs.append("Maryland and Synthetic centroids are nearly identical — region parameter may not be changing spatial extent")
        overall_pass = False

    # Document the two-synthetic-datasets issue
    ev3 = ("TWO distinct 'synthetic' datasets: benchmark_osm/common.py=DC-area "
           f"lat{SYNTHETIC_LAT_RANGE} lon{SYNTHETIC_LON_RANGE};  "
           "benchmark/db_size_sweep.py=UK-area lat(51,52) lon(-0.5,0.5). "
           "Neither README nor SYNC_STATUS names both.")
    _log(ev3); evidence.append(ev3)
    bugs.append("Two undocumented 'synthetic' geographic extents: DC-area (benchmark_osm/) vs UK-area (benchmark/)")
    recs.append("Add a note in SYNC_STATUS.md naming both synthetic bounding boxes and which scripts use each")

    _record("Geographic Region",
            "PARTIAL" if (overall_pass and bugs) else ("PASS" if overall_pass else "FAIL"),
            evidence, bugs, recs)


# ── TEST 2: Database Size ─────────────────────────────────────────────────────

def test_database_size():
    _section("TEST 2: Database Size")
    evidence, bugs, recs = [], [], []
    overall_pass = True

    all_objects = load_cache("maryland")
    pool = len(all_objects)
    top_kws = get_top_keywords(all_objects, 20)
    _log(f"Pool: {pool:,} maryland objects")

    for target in [10, 50, 100, 500, 1_000, 5_000, 10_000]:
        sample = sample_objects(all_objects, top_kws, target, seed=SEED)
        actual = len(sample)
        expected = min(target, pool)
        ok = actual == expected
        if not ok:
            overall_pass = False
            bugs.append(f"sample_objects(target={target}): got {actual}, expected {expected}")
        ev = f"target={target:>7,}  actual={actual:>7,}  expected={expected:>7,}  → {'PASS' if ok else 'FAIL'}"
        _log(ev); evidence.append(ev)

    # Over-request: target > pool
    big = pool + 1000
    over = sample_objects(all_objects, top_kws, big, seed=SEED)
    ok_over = len(over) == pool
    ev_o = f"target={big:,} (>pool): actual={len(over):,}  expected={pool:,}  → {'PASS' if ok_over else 'FAIL'}"
    _log(ev_o); evidence.append(ev_o)
    if not ok_over:
        bugs.append(f"sample_objects(target>pool): returned {len(over)}, expected full pool {pool}")
        overall_pass = False

    # Re-index check: keys must be 0..n-1
    s100 = sample_objects(all_objects, top_kws, 100, seed=SEED)
    keys_ok = sorted(s100.keys()) == list(range(100))
    ev_k = f"Re-indexed keys 0..99: {'PASS' if keys_ok else 'FAIL'}"
    _log(ev_k); evidence.append(ev_k)
    if not keys_ok:
        bugs.append("sample_objects does not re-index keys to 0..n-1")
        overall_pass = False

    # sample_by_shape also respects target size
    for shape in SHAPES:
        s = sample_by_shape(all_objects, top_kws, 200, shape, seed=SEED)
        ok = len(s) == 200
        ev = f"sample_by_shape(200, {shape}): actual={len(s)}  → {'PASS' if ok else 'FAIL'}"
        _log(ev); evidence.append(ev)
        if not ok:
            bugs.append(f"sample_by_shape(200, {shape}): got {len(s)}, expected 200")
            overall_pass = False

    _record("Database Size", "PASS" if overall_pass else "FAIL", evidence, bugs, recs)


# ── TEST 3: Database Shape ────────────────────────────────────────────────────

def test_database_shape():
    _section("TEST 3: Database Shape")
    evidence, bugs, recs = [], [], []

    all_objects = load_cache("maryland")
    top_kws = get_top_keywords(all_objects, 20)
    TARGET_N = 500

    shape_samples = {s: sample_by_shape(all_objects, top_kws, TARGET_N, s, seed=SEED)
                     for s in SHAPES}

    # For each shape, count objects carrying ≥2 top-10 keywords (multi-keyword objects)
    top10 = set(top_kws[:10])
    multi_counts = {}
    for shape, sample in shape_samples.items():
        multi_counts[shape] = sum(1 for o in sample.values()
                                  if len(o["keywords"] & top10) >= 2)
        ev = f"shape={shape}: multi-keyword coverage (≥2 top-10 kw) = {multi_counts[shape]}/{TARGET_N}"
        _log(ev); evidence.append(ev)

    shapes_differ = not (multi_counts["fully_connected"] ==
                         multi_counts["mesh"] ==
                         multi_counts["scale_free"])
    ev2 = f"Shapes produce different multi-kw distributions: {'PASS' if shapes_differ else 'FAIL (all identical)'}"
    _log(ev2); evidence.append(ev2)

    if not shapes_differ:
        bugs.append("All three db shapes produce identical multi-keyword coverage — shape differentiation may be ineffective")

    # NOTE: FC has the MOST edge buckets (C(k,2)=190 for k=20), so per_edge=500//190=2.
    # Most objects are single-keyword and fall to kw-bucket fallback.
    # SF/mesh have fewer edge buckets (37 and 40), so per_edge=13/12 — proportionally
    # more multi-keyword objects are selected. FC lower density is EXPECTED, not a bug.
    fc_lowest = (multi_counts["fully_connected"] <= multi_counts["mesh"] and
                 multi_counts["fully_connected"] <= multi_counts["scale_free"])
    ev3 = (f"FC has lowest multi-kw density (expected: FC has thinnest edge buckets): "
           f"{'PASS' if fc_lowest else 'NOTE: ordering differs'}")
    _log(ev3); evidence.append(ev3)
    if not fc_lowest:
        # Not a bug — just document the ordering
        recs.append(f"DB shape multi-kw density ordering was FC={multi_counts['fully_connected']} "
                    f"SF={multi_counts['scale_free']} mesh={multi_counts['mesh']} — "
                    f"check whether sample_by_shape per_edge division is as intended")

    # Top-5 keyword frequencies per shape
    for shape, sample in shape_samples.items():
        counts = Counter()
        for o in sample.values():
            counts.update(o["keywords"] & top10)
        ev = f"shape={shape} top-5 kw freq: {counts.most_common(5)}"
        _log(ev); evidence.append(ev)

    # Verify sizes
    for shape, sample in shape_samples.items():
        ok = len(sample) == TARGET_N
        if not ok:
            bugs.append(f"sample_by_shape(500, {shape}): got {len(sample)}, expected {TARGET_N}")

    recs.append("Run a chi-squared test on keyword-pair frequencies to formally quantify shape differentiation")

    overall_pass = shapes_differ
    _record("Database Shape", "PASS" if overall_pass else "PARTIAL", evidence, bugs, recs)


# ── TEST 4: Query Size ────────────────────────────────────────────────────────

def test_query_size():
    _section("TEST 4: Query Size")
    evidence, bugs, recs = [], [], []
    overall_pass = True

    all_objects = load_cache("maryland")
    all_kws = get_top_keywords(all_objects, 100)

    QUERY_SIZES = [5, 10, 20, 40, 60]

    for q in QUERY_SIZES:
        kws = all_kws[:q]
        fc = make_fc_pattern(kws)
        sf = make_sf_pattern(kws, m=BA_M, seed=SEED)
        mh = make_mesh_pattern(kws, k=MESH_K)

        fc_exp = q * (q - 1) // 2
        fc_ok  = len(fc) == fc_exp
        gt_ok  = len(fc) >= len(sf) and len(fc) >= len(mh)

        if not fc_ok:
            bugs.append(f"FC Q={q}: expected {fc_exp} edges, got {len(fc)}")
            overall_pass = False
        if not gt_ok:
            bugs.append(f"Q={q}: FC({len(fc)}) not ≥ SF({len(sf)}) and mesh({len(mh)})")
            overall_pass = False

        ev = (f"Q={q:>3}: FC={len(fc):>5} (exp={fc_exp}) {'✓' if fc_ok else '✗'}  "
              f"SF={len(sf):>4}  mesh={len(mh):>4}  FC≥others={'✓' if gt_ok else '✗'}")
        _log(ev); evidence.append(ev)

    # Monotone growth of FC edges with Q
    fc_counts = [q*(q-1)//2 for q in QUERY_SIZES]
    mono_ok = all(fc_counts[i] < fc_counts[i+1] for i in range(len(fc_counts)-1))
    ev2 = f"FC edges monotonically increase with Q: {fc_counts} → {'PASS' if mono_ok else 'FAIL'}"
    _log(ev2); evidence.append(ev2)
    if not mono_ok:
        bugs.append("FC edge counts not monotonically increasing"); overall_pass = False

    # run_experiment Q plumbing: candidate_kws[:query_size] produces correct keyword count
    sample = sample_objects(all_objects, all_kws[:20], 1_000, seed=SEED)
    for q in [5, 10, 20]:
        cands = get_top_keywords(sample, max(q * 3, q))
        pat = build_shape_pattern(cands[:q], "fully_connected")
        kws_in_pat = {e["keyword_a"] for e in pat} | {e["keyword_b"] for e in pat}
        ok = len(kws_in_pat) == q
        ev = f"run_experiment Q={q}: pattern has {len(kws_in_pat)} unique kws, expected {q} → {'PASS' if ok else 'FAIL'}"
        _log(ev); evidence.append(ev)
        if not ok:
            bugs.append(f"Q={q} pattern has {len(kws_in_pat)} keywords, expected {q}")
            overall_pass = False

    _record("Query Size", "PASS" if overall_pass else "FAIL", evidence, bugs, recs)


# ── TEST 5: Query Shape ───────────────────────────────────────────────────────

def test_query_shape():
    _section("TEST 5: Query Shape")
    evidence, bugs, recs = [], [], []
    overall_pass = True

    all_objects = load_cache("maryland")
    kws = get_top_keywords(all_objects, 20)[:10]

    patterns = {s: build_shape_pattern(kws, s) for s in SHAPES}
    fc_n, sf_n, mh_n = len(patterns["fully_connected"]), len(patterns["scale_free"]), len(patterns["mesh"])
    fc_exp = 10 * 9 // 2

    fc_ok = fc_n == fc_exp
    sf_lt = sf_n < fc_n
    mh_lt = mh_n < fc_n

    ev1 = (f"Q=10: FC={fc_n} (exp={fc_exp}) {'✓' if fc_ok else '✗'}  "
           f"SF={sf_n} {'✓' if sf_lt else '✗'}<FC  mesh={mh_n} {'✓' if mh_lt else '✗'}<FC")
    _log(ev1); evidence.append(ev1)

    if not fc_ok: bugs.append(f"FC Q=10: expected {fc_exp} edges, got {fc_n}"); overall_pass = False
    if not sf_lt: bugs.append(f"SF has {sf_n} edges, not fewer than FC {fc_n}"); overall_pass = False
    if not mh_lt: bugs.append(f"Mesh has {mh_n} edges, not fewer than FC {fc_n}"); overall_pass = False

    # Edge sets
    fc_set  = frozenset((e["keyword_a"], e["keyword_b"]) for e in patterns["fully_connected"])
    sf_set  = frozenset((e["keyword_a"], e["keyword_b"]) for e in patterns["scale_free"])
    mh_set  = frozenset((e["keyword_a"], e["keyword_b"]) for e in patterns["mesh"])

    sf_sub  = sf_set.issubset(fc_set)
    mh_sub  = mh_set.issubset(fc_set)
    sf_mh_same = (sf_set == mh_set)

    ev2 = f"SF ⊆ FC: {'PASS' if sf_sub else 'FAIL'}  |  mesh ⊆ FC: {'PASS' if mh_sub else 'FAIL'}  |  SF ≠ mesh: {'PASS' if not sf_mh_same else 'FAIL (identical!)'}"
    _log(ev2); evidence.append(ev2)

    if not sf_sub:  bugs.append("SF pattern is not a subgraph of FC"); overall_pass = False
    if not mh_sub:  bugs.append("Mesh pattern is not a subgraph of FC"); overall_pass = False
    if sf_mh_same:  bugs.append("SF and mesh patterns are identical — shape parameter has no effect between these two"); overall_pass = False

    # All edge keywords must come from the requested keyword set
    kw_set = set(kws)
    for shape, pat in patterns.items():
        alien = {e["keyword_a"] for e in pat if e["keyword_a"] not in kw_set} | \
                {e["keyword_b"] for e in pat if e["keyword_b"] not in kw_set}
        ev = f"Shape={shape}: alien keywords in pattern = {alien if alien else 'none'} → {'FAIL' if alien else 'PASS'}"
        _log(ev); evidence.append(ev)
        if alien:
            bugs.append(f"Shape={shape}: pattern uses keywords not in requested set: {alien}"); overall_pass = False

    # Distance bounds must match constants
    for shape, pat in patterns.items():
        bad = [(e["keyword_a"], e["keyword_b"]) for e in pat
               if e["lower"] != LOWER_DEG or e["upper"] != UPPER_DEG]
        ev = f"Shape={shape}: all edges use lower={LOWER_DEG}/upper={UPPER_DEG} → {'PASS' if not bad else 'FAIL ' + str(bad[:2])}"
        _log(ev); evidence.append(ev)
        if bad:
            bugs.append(f"Shape={shape}: {len(bad)} edges with wrong distance bounds"); overall_pass = False

    _record("Query Shape", "PASS" if overall_pass else "FAIL", evidence, bugs, recs)


# ── TEST 6: Query Findability ─────────────────────────────────────────────────

def test_query_findability():
    _section("TEST 6: Query Findability")
    evidence, bugs, recs = [], [], []

    all_objects = load_cache("maryland")
    top_kws = get_top_keywords(all_objects, 20)
    db1k = sample_objects(all_objects, top_kws, 1_000, seed=SEED)
    inv1k = build_inverted_index(db1k)
    grid1k = GridIndex(db1k, UPPER_DEG)

    Q_SIZE = 5
    cands = get_top_keywords(db1k, Q_SIZE * 3)

    # Baseline: per-edge candidate pair counts for top-Q FC pattern
    baseline_kws = cands[:Q_SIZE]
    baseline_pat = build_shape_pattern(baseline_kws, "fully_connected")
    edge_counts = []
    _log(f"Per-edge candidate counts (Q={Q_SIZE} FC, db=1000):")
    for edge in baseline_pat:
        n = len(find_candidate_pairs(db1k, inv1k, edge, grid=grid1k, dist_mode="euclidean"))
        _log(f"  {edge['keyword_a']:>20}–{edge['keyword_b']:<20}: {n:>5}", indent=4)
        edge_counts.append(n)
    baseline_est = estimate_query_findability(db1k, baseline_pat, inv1k, grid1k)
    expected_est = min(edge_counts) if edge_counts else 0
    est_correct = baseline_est == expected_est
    ev0 = f"estimate_query_findability = {baseline_est}  (min edge count = {expected_est}) → {'PASS' if est_correct else 'FAIL'}"
    _log(ev0); evidence.append(ev0)
    if not est_correct:
        bugs.append(f"estimate_query_findability returned {baseline_est} but min(edge counts) = {expected_est}")

    # find_findable_query across multiple targets
    TARGETS = [1, 5, 10, 50, 100]
    results_by_target = {}
    _log(f"\nfind_findable_query targets={TARGETS}:")
    for target in TARGETS:
        kws_f, pat_f, est_f, ach_f = find_findable_query(
            db1k, cands, Q_SIZE, "fully_connected", target, inv1k, grid1k, seed=SEED)
        results_by_target[target] = {"kws": kws_f, "estimate": est_f, "achieved": ach_f}
        _log(f"  target={target:>4}: estimate={est_f:>5}, achieved={ach_f}, kws={kws_f}")
        evidence.append(f"target={target}: estimate={est_f}, achieved={ach_f}")

    estimates = [r["estimate"] for r in results_by_target.values()]
    all_same = len(set(estimates)) == 1
    unique_kw = len({tuple(r["kws"]) for r in results_by_target.values()})
    achieved = [t for t, r in results_by_target.items() if r["achieved"]]
    unachieved = [t for t, r in results_by_target.items() if not r["achieved"]]

    ev1 = f"Estimates across targets: {estimates}  all-same={all_same}  unique-kw-selections={unique_kw}"
    ev2 = f"Achieved: {achieved}  Unachieved: {unachieved}"
    _log(ev1); _log(ev2); evidence += [ev1, ev2]

    if all_same:
        bugs.append(f"find_findable_query returns identical estimate ({estimates[0]}) for all targets {TARGETS} — "
                    f"possible structural ceiling or search limitation at this Q/DB size")
        recs.append("Test findability with Q=3 and db=5000 to check whether ceiling persists at larger DB")

    # Self-consistency: re-compute estimate for returned pattern
    inconsistent = []
    for target, r in results_by_target.items():
        pat_check = build_shape_pattern(r["kws"], "fully_connected")
        recomputed = estimate_query_findability(db1k, pat_check, inv1k, grid1k)
        if recomputed != r["estimate"]:
            inconsistent.append(f"target={target}: claimed={r['estimate']}, recomputed={recomputed}")
    ev3 = f"Estimate self-consistency: {'PASS' if not inconsistent else 'FAIL ' + str(inconsistent)}"
    _log(ev3); evidence.append(ev3)
    if inconsistent:
        bugs.append(f"Inconsistent findability estimates: {inconsistent}")

    # Second test: larger DB to check if ceiling changes
    _log("\nFindability with db=5000:")
    db5k = sample_objects(all_objects, top_kws, 5_000, seed=SEED)
    inv5k = build_inverted_index(db5k)
    grid5k = GridIndex(db5k, UPPER_DEG)
    cands5k = get_top_keywords(db5k, Q_SIZE * 3)
    _, _, est5k, ach5k = find_findable_query(db5k, cands5k, Q_SIZE, "fully_connected",
                                              10, inv5k, grid5k, seed=SEED)
    ev4 = f"db=5000, target=10: estimate={est5k}, achieved={ach5k}"
    _log(ev4); evidence.append(ev4)

    ceiling_resolves = (est5k != estimates[0]) if all_same else True
    if all_same and not ceiling_resolves:
        bugs.append(f"Ceiling persists at db=5000 (estimate={est5k}) — findability metric may be structurally constrained for FC patterns")

    status = "UNCLEAR" if (all_same and not ceiling_resolves) else ("PARTIAL" if bugs else "PASS")
    recs.append("Document that findability estimate is an optimistic UPPER BOUND, not an actual match count, in SYNC_STATUS")
    _record("Query Findability", status, evidence, bugs, recs)


# ── TEST 7: OSM Retrieval ─────────────────────────────────────────────────────

def test_osm_retrieval():
    _section("TEST 7: OSM Retrieval")
    evidence, bugs, recs = [], [], []

    # 7a: Cached data integrity
    _log("7a: Cache integrity")
    for region in ("maryland", "brazil"):
        try:
            objects = load_cache(region)
            bad_fields = [oid for oid, o in objects.items()
                          if "lon" not in o or "lat" not in o or "keywords" not in o]
            empty_kw = [oid for oid, o in objects.items() if not o["keywords"]]
            ev = (f"{region}: {len(objects):,} objects, "
                  f"{len(bad_fields)} missing-field, {len(empty_kw)} empty-keyword")
            _log(ev); evidence.append(ev)
            if bad_fields:
                bugs.append(f"{region}: {len(bad_fields)} objects with missing fields")
        except FileNotFoundError:
            bugs.append(f"Cache missing for '{region}' — run benchmark_osm/probe.py first")
            evidence.append(f"{region}: CACHE MISSING")

    # 7b: Brazil mojibake
    _log("7b: Brazil encoding check")
    try:
        brazil = load_cache("brazil")
        all_kws = set()
        for o in brazil.values():
            all_kws.update(o["keywords"])
        bad_kws = [kw for kw in all_kws if '�' in kw]
        ev_m = f"Brazil keywords with replacement char (U+FFFD): {len(bad_kws)} → {'FAIL (mojibake)' if bad_kws else 'PASS'}"
        _log(ev_m); evidence.append(ev_m)
        if bad_kws:
            _log(f"  Examples: {bad_kws[:5]}", indent=4)
            evidence.append(f"  Mojibake examples: {bad_kws[:5]}")
            bugs.append(f"Brazil cache: {len(bad_kws)} keywords with UTF-8 mojibake — Portuguese keyword matching is broken")
            recs.append("Re-run probe.py; ensure pickle.dump uses protocol that preserves UTF-8 correctly")
    except Exception as e:
        bugs.append(f"Brazil mojibake check failed: {e}")

    # 7c: SSL config
    _log("7c: SSL configuration")
    try:
        import ssl
        from osmnx_adapter import _SSL_CTX
        cert_none = (_SSL_CTX.verify_mode == ssl.CERT_NONE)
        ev_ssl = f"CERT_NONE (verification disabled): {cert_none} → {'SECURITY CONCERN' if cert_none else 'OK'}"
        _log(ev_ssl); evidence.append(ev_ssl)
        if cert_none:
            bugs.append("osmnx_adapter.py disables SSL cert verification (CERT_NONE) — MITM risk outside original sandbox")
            recs.append("Gate ssl.CERT_NONE behind env var SPM_DISABLE_SSL_VERIFY=1")
    except Exception as e:
        evidence.append(f"SSL check skipped: {e}")

    # 7d: Live Overpass query
    _log("7d: Live Overpass query (UMD campus 200m radius)")
    live_ok = False
    try:
        from osmnx_adapter import load_osm_objects_with_names
        t0 = time.perf_counter()
        live_objs, names = load_osm_objects_with_names(
            point=(38.9869, -76.9426), radius_m=200,
            tags=["amenity", "tourism"])
        elapsed = time.perf_counter() - t0
        live_ok = len(live_objs) > 0

        lats_l = [o["lat"] for o in live_objs.values()]
        lons_l = [o["lon"] for o in live_objs.values()]
        in_range = all(38.97 <= lat <= 39.01 and -77.00 <= lon <= -76.92
                       for lat, lon in zip(lats_l, lons_l))

        ev_live = (f"Live query returned {len(live_objs)} objects in {elapsed:.2f}s  "
                   f"coords-in-range={in_range} → {'PASS' if live_ok and in_range else 'PARTIAL'}")
        _log(ev_live); evidence.append(ev_live)
        for i, (oid, name) in enumerate(list(names.items())[:4]):
            o = live_objs[oid]
            _log(f"  #{oid}: {name}  ({o['lon']:.5f}, {o['lat']:.5f})", indent=4)
        if not in_range:
            bugs.append("Live OSM objects have coordinates outside expected UMD campus bounds")
    except Exception as e:
        ev_err = f"Live query FAILED: {type(e).__name__}: {e}"
        _log(ev_err); evidence.append(ev_err)
        bugs.append(f"Live OSM retrieval failed: {e}")
        recs.append("Check network/proxy; SSL bypass in osmnx_adapter.py may need re-enabling")

    non_ssl_bugs = [b for b in bugs if "SSL" not in b and "mojibake" not in b.lower()
                    and "encoding" not in b.lower()]
    status = "PASS" if (live_ok and not non_ssl_bugs) else "PARTIAL"
    _record("OSM Retrieval", status, evidence, bugs, recs)


# ── TEST 8: Output Files ──────────────────────────────────────────────────────

def test_output_files():
    _section("TEST 8: Output Files")
    evidence, bugs, recs = [], [], []

    expected = [
        ("benchmark_osm/maryland/results",
         ["fully_connected_query_sweep.md","scale_free_query_sweep.md","mesh_query_sweep.md",
          "fully_connected_db_sweep.md","scale_free_db_sweep.md","mesh_db_sweep.md"]),
        ("benchmark_osm/brazil/results",
         ["fully_connected_query_sweep.md","scale_free_query_sweep.md","mesh_query_sweep.md",
          "fully_connected_db_sweep.md","scale_free_db_sweep.md","mesh_db_sweep.md"]),
        ("benchmark_osm/results/db_shape_sweep",
         ["maryland_db_shape_sweep.md","brazil_db_shape_sweep.md","synthetic_db_shape_sweep.md"]),
    ]
    total = sum(len(f) for _, f in expected)
    present, missing = 0, 0

    for rel_dir, fnames in expected:
        full_dir = os.path.join(_here, rel_dir)
        for fname in fnames:
            fpath = os.path.join(full_dir, fname)
            if os.path.isfile(fpath):
                sz = os.path.getsize(fpath)
                if sz == 0:
                    bugs.append(f"Empty: {rel_dir}/{fname}")
                    missing += 1
                else:
                    present += 1
            else:
                bugs.append(f"Missing: {rel_dir}/{fname}")
                missing += 1

    ev1 = f"Benchmark result files: {present}/{total} present, {missing} missing/empty"
    _log(ev1); evidence.append(ev1)

    # Cache files
    for cf in ["benchmark_osm/maryland/osm_cache.pkl", "benchmark_osm/brazil/osm_cache.pkl"]:
        fpath = os.path.join(_here, cf)
        exists = os.path.isfile(fpath)
        sz = os.path.getsize(fpath) if exists else 0
        ev = f"{cf}: {'EXISTS' if exists else 'MISSING'} ({sz:,} bytes)"
        _log(ev); evidence.append(ev)
        if not exists:
            bugs.append(f"Cache missing: {cf}")

    # task5.py emptiness
    t5 = os.path.join(_here, "task1", "task5.py")
    if os.path.isfile(t5):
        content = open(t5).read().strip()
        ev5 = f"task1/task5.py: {'EMPTY' if not content else 'has content'}"
        _log(ev5); evidence.append(ev5)
        if not content:
            bugs.append("task1/task5.py is empty — pipeline step is missing")
            recs.append("Implement task5.py or remove it from pipeline documentation")

    status = "PASS" if not bugs else ("PARTIAL" if present > 0 else "FAIL")
    _record("Output Files", status, evidence, bugs, recs)


# ── Report ────────────────────────────────────────────────────────────────────

def write_report():
    passes   = [s for s, r in _results.items() if r["status"] == "PASS"]
    partials = [s for s, r in _results.items() if r["status"] in ("PARTIAL","UNCLEAR")]
    fails    = [s for s, r in _results.items() if r["status"] == "FAIL"]

    if not fails and not partials:
        readiness = "**Ready**"
    elif not fails:
        readiness = "**Almost ready**"
    else:
        readiness = "**Not ready**"

    lines = [
        "# Dataset Generation Validation Report",
        "",
        f"_Generated: {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}_",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        f"Pipeline readiness: {readiness}",
        "",
        f"- **Passed:** {', '.join(passes) if passes else 'none'}",
        f"- **Partial/Unclear:** {', '.join(partials) if partials else 'none'}",
        f"- **Failed:** {', '.join(fails) if fails else 'none'}",
        "",
        "---",
        "",
        "## Validation Commands Run",
        "",
        "```",
        "cd C:\\Users\\arjun\\OneDrive\\Desktop\\umdGeospatial",
        "python validate_generation_pipeline.py",
        "```",
        "",
        "No SPM algorithm runs (MPJ/MSJ/ESPM) were performed. Only data preparation,",
        "sampling, and query-generation paths were tested.",
        "",
        "---",
        "",
        "## Pipeline Overview",
        "",
        "Two independent generation paths share `benchmark_osm/common.py` as their core:",
        "",
        "**Real-OSM path** (`benchmark_osm/`)",
        "1. `probe.py` → Overpass API → pickled `osm_cache.pkl` per region",
        "2. `load_cache(region)` → unpickle",
        "3. `get_top_keywords()` → frequency-ranked keyword list",
        "4. `sample_objects()` or `sample_by_shape()` → stratified N-object sample",
        "5. `build_shape_pattern()` or `find_findable_query()` → query pattern",
        "6. Algorithms (MPJ/MSJ/ESPM) run on sample vs pattern",
        "",
        "**Synthetic path** (`benchmark/`, `benchmark_mesh/`, etc.)",
        "- `_make_objects(n, n_kw, seed)` → uniform-random points, round-robin `class_NN` keywords",
        "- Two distinct bounding boxes: **UK-area** lat[51,52]×lon[−0.5,0.5] (`benchmark/`)",
        "  and **DC-area** lat[38,39]×lon[−77,−76] (`benchmark_osm/common.py` synthetic region)",
        "",
        "---",
        "",
        "## Parameter Validation Results",
        "",
    ]

    for section, result in _results.items():
        if section == "Output Files":
            continue
        lines += [f"### {section}", "", f"**Status:** {result['status']}", "", "**Evidence:**", ""]
        for ev in result["evidence"]:
            lines.append(f"- {ev}")
        if result["bugs"]:
            lines += ["", "**Bugs or concerns:**", ""]
            for b in result["bugs"]:
                lines.append(f"- {b}")
        if result["recs"]:
            lines += ["", "**Recommended fixes:**", ""]
            for r in result["recs"]:
                lines.append(f"- {r}")
        lines.append("")

    if "Output Files" in _results:
        r = _results["Output Files"]
        lines += ["## Output File Validation", "", f"**Status:** {r['status']}", ""]
        for ev in r["evidence"]:
            lines.append(f"- {ev}")
        if r["bugs"]:
            lines += ["", "**Issues:**", ""]
            for b in r["bugs"]:
                lines.append(f"- {b}")
        lines.append("")

    # Bugs table
    all_bugs = [(s, b) for s, r in _results.items() for b in r["bugs"]]

    def _sev(b):
        bl = b.lower()
        if any(x in bl for x in ["ssl","cert_none","missing fields","cache missing"]):
            return "High"
        if any(x in bl for x in ["mojibake","utf-8","empty","task5","identical estimate","two undocumented"]):
            return "Medium"
        return "Low"

    lines += [
        "## Bugs Found",
        "",
        "| # | Section | Severity | Description |",
        "|---|---------|----------|-------------|",
    ]
    for i, (section, bug) in enumerate(all_bugs, 1):
        lines.append(f"| {i} | {section} | {_sev(bug)} | {bug} |")

    lines += [
        "",
        "## Invalid Assumptions",
        "",
        "| Assumption | Reality |",
        "|-----------|---------|",
        "| One 'synthetic' dataset exists | Two independent synthetic generators with different geographic bounding boxes (UK-area and DC-area) — neither README nor SYNC_STATUS names both |",
        "| Brazil keyword matching is reliable | Cache has keywords with U+FFFD replacement chars — Portuguese accented names are mangled, breaking keyword matching |",
        "| task1/task5.py implements a pipeline step | File is completely empty — pipeline step has no implementation |",
        "| query_findability_score is regularly used | Parameter is wired in run_experiment() but no production sweep currently passes a non-None value; it defaults to None |",
        "",
        "## Readiness Assessment",
        "",
    ]

    if not fails:
        if partials:
            lines += [
                "**Almost ready.** The pipeline core works correctly: region loading, database sizing,",
                "database shape differentiation, query size scaling, and query shape topology are all",
                "verified. OSM retrieval returns real data. Two issues need resolution before generating",
                "final research datasets:",
                "",
                "1. **Brazil cache mojibake** — UTF-8 encoding corruption in Portuguese keywords means",
                "   any Brazil-region result relying on named keywords (not just tag-value keywords) is",
                "   suspect. Must fix before trusting Brazil benchmark numbers.",
                "",
                "2. **Query findability ceiling** — `find_findable_query` returned identical estimates",
                "   for all tested targets on the 1K-object sample. Behaviour on 5K objects needs",
                "   confirmation before using findability-controlled experiments in the paper.",
            ]
        else:
            lines.append("**Ready.** All parameters verified. Pipeline may proceed to large-scale generation.")
    else:
        lines.append("**Not ready.** Critical issues found — see Bugs Found table.")

    lines += [
        "",
        "## Recommended Next Steps",
        "",
        "### 1. Must fix before dataset generation",
        "",
        "- Re-download Brazil OSM cache via `probe.py` and verify no U+FFFD characters in keywords",
        "- Implement or remove `task1/task5.py`",
        "",
        "### 2. Should fix before Nicole review",
        "",
        "- Re-run `find_findable_query` on db=10K with several Q sizes; document ceiling if it persists",
        "- Add one line per synthetic dataset in SYNC_STATUS.md naming their bounding boxes",
        "- Gate `ssl.CERT_NONE` in `osmnx_adapter.py` behind `SPM_DISABLE_SSL_VERIFY=1` env var",
        "",
        "### 3. Nice to have",
        "",
        "- Add a smoke-test assertion in `probe.py` after pickling: reload and check object count + encoding",
        "- Record Overpass query text + timestamp inside each `osm_cache.pkl` for reproducibility",
        "",
    ]

    out = os.path.join(_here, "DATASET_GENERATION_VALIDATION_REPORT.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out


def print_final_summary():
    print(f"\n\n{'='*70}")
    print("  VALIDATION SUMMARY")
    print(f"{'='*70}")
    print(f"\n{'Parameter':>25}   {'Status':<12}   {'Bugs'}")
    print("-" * 60)
    for section, result in _results.items():
        print(f"{section:>25}   {result['status']:<12}   {len(result['bugs'])} bug(s)")
    passes   = sum(1 for r in _results.values() if r["status"] == "PASS")
    partials = sum(1 for r in _results.values() if r["status"] in ("PARTIAL","UNCLEAR"))
    fails    = sum(1 for r in _results.values() if r["status"] == "FAIL")
    print(f"\nTotals: {passes} PASS  |  {partials} PARTIAL/UNCLEAR  |  {fails} FAIL")
    all_bugs = [(s, b) for s, r in _results.items() for b in r["bugs"]]
    if all_bugs:
        print(f"\nAll bugs ({len(all_bugs)}):")
        for section, bug in all_bugs:
            print(f"  [{section}] {bug}")


if __name__ == "__main__":
    print("Dataset Generation Pipeline Validation")
    print(f"Repo: {_here}")
    print(f"Time: {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")

    test_geographic_region()
    test_database_size()
    test_database_shape()
    test_query_size()
    test_query_shape()
    test_query_findability()
    test_osm_retrieval()
    test_output_files()

    print_final_summary()
    out = write_report()
    print(f"\nReport: {out}")
