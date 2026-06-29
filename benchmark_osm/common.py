"""
common.py — shared helpers for real-OSM benchmarks.

Loads cached POI data for Maryland / Brazil and runs MPJ, MSJ, ESPM
on stratified samples with the same three query topologies used for
synthetic experiments (fully-connected, scale-free / BA, mesh / ring-lattice).

Distance: Euclidean degrees (UPPER_DEG = 0.02 deg ≈ 2 km at mid-latitudes).
ESPM uses Euclidean internally so all algorithms share one metric.

─────────────────────────────────────────────────────────────────────────────
DESIGN NOTE — what "shape" controls what
─────────────────────────────────────────────────────────────────────────────
Two entry points; they differ in which graph(s) the shape parameter applies to:

  run_one(objects_sample, top_kws, topology)
      • `topology` shapes the QUERY GRAPH ONLY.
        The pattern edges (keyword pairs + distance bounds) are wired as a
        fully-connected clique, Barabási-Albert scale-free, or ring-lattice
        mesh — but the choice of which objects to include in the database
        sample is determined solely by keyword frequency (sample_objects()),
        not by any graph structure.
      • Used by: maryland/query_size_sweep.py, maryland/db_size_sweep.py,
                 brazil/query_size_sweep.py, brazil/db_size_sweep.py.

  run_experiment(region, db_size, db_shape, query_size, query_shape, ...)
      • `db_shape` controls DATABASE SAMPLING: sample_by_shape() stratifies
        which objects are selected into the database by the keyword-pair edges
        of db_shape (fully-connected draws evenly across all C(k,2) keyword
        pairs; mesh concentrates on ring-lattice pairs; scale-free concentrates
        around hub-keyword pairs).
      • `query_shape` controls the QUERY PATTERN — the same way as `topology`
        in run_one().
      • The two parameters are fully independent.
      • Used by: db_shape_sweep.py.

Summary:
  query_size_sweep.py / db_size_sweep.py → only query shape varies
  db_shape_sweep.py                      → db shape AND query shape vary
─────────────────────────────────────────────────────────────────────────────
"""

import os, sys, pickle, random, time, threading
from collections import Counter

_here   = os.path.dirname(os.path.abspath(__file__))
_paper1 = os.path.normpath(os.path.join(_here, '..', 'paper1'))
_paper2 = os.path.normpath(os.path.join(_here, '..', 'paper2'))
for _p in (_paper1, _paper2):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from spm  import (build_inverted_index, GridIndex, find_candidate_pairs,
                  run_pattern as run_mpj, run_msj)
from espm import build_ilq, run_espm

# ── Parameters ────────────────────────────────────────────────────────────────
UPPER_DEG   = 0.02          # ≈ 2.2 km latitude, 1.7 km longitude at 39 N
LOWER_DEG   = 0.0
# MAX_MATCHES = 10 means algorithms stop at 10 matches and return early.
# Runs hitting the cap are labeled "(cap)" in result tables — they do NOT
# represent the full join cost (the algorithm stopped early). To measure
# total join time for the final paper, set MAX_MATCHES = 0 (unlimited).
MAX_MATCHES  = 10
TIMEOUT_S    = 1800          # 30 min for MSJ
MPJ_TIMEOUT  = 300           # 5 min for MPJ (known to not scale past 10K)
ESPM_TIMEOUT = 120           # 2 min for ESPM (dense e-match on real data)
SEED         = 42
MESH_K      = 4
BA_M        = 2

# OSM tag values that are too generic to be meaningful SPM keywords
_NOISE = {"yes", "no"}


def get_ilq_params(n):
    if n <= 1_000:
        return {"split": 4,  "lmin": 2, "lmax": 6}
    elif n <= 5_000:
        return {"split": 16, "lmin": 3, "lmax": 8}
    elif n <= 15_000:
        return {"split": 32, "lmin": 4, "lmax": 10}
    else:
        return {"split": 64, "lmin": 5, "lmax": 12}


# ── Data ──────────────────────────────────────────────────────────────────────

def load_cache(region_name):
    """Return the cached OSM object dict for *region_name*."""
    path = os.path.join(_here, region_name, "osm_cache.pkl")
    with open(path, "rb") as f:
        return pickle.load(f)


def get_top_keywords(objects, n):
    """Top-n most frequent keywords, excluding generic noise tokens."""
    counts = Counter()
    for obj in objects.values():
        for kw in obj["keywords"]:
            if kw not in _NOISE and len(kw) >= 2:
                counts[kw] += 1
    return [kw for kw, _ in counts.most_common(n)]


def sample_objects(objects, top_kws, target_n, seed=SEED):
    """
    Stratified sample of target_n objects.
    Guarantees at least (target_n // len(top_kws)) objects per top keyword.
    Returns a fresh dict re-indexed 0 .. target_n-1.
    """
    if len(objects) <= target_n:
        return {i: obj for i, obj in enumerate(objects.values())}

    rng = random.Random(seed)

    # Assign each object to its first matching top keyword
    buckets   = {kw: [] for kw in top_kws}
    remainder = []
    for oid, obj in objects.items():
        placed = False
        for kw in top_kws:
            if kw in obj["keywords"]:
                buckets[kw].append(oid)
                placed = True
                break
        if not placed:
            remainder.append(oid)

    per_kw   = max(1, target_n // len(top_kws))
    selected = []
    for kw in top_kws:
        bkt = list(buckets[kw])
        rng.shuffle(bkt)
        selected.extend(bkt[:per_kw])

    # Fill remaining slots from bucket overflow + unmatched objects
    extras = []
    for kw in top_kws:
        extras.extend(buckets[kw][per_kw:])
    extras.extend(remainder)
    rng.shuffle(extras)
    need = target_n - len(selected)
    selected.extend(extras[:need])
    selected = selected[:target_n]

    return {i: objects[oid] for i, oid in enumerate(selected)}


# ── Pattern builders ──────────────────────────────────────────────────────────

def _edge(ka, kb):
    return {"keyword_a": ka, "keyword_b": kb,
            "lower": LOWER_DEG, "upper": UPPER_DEG,
            "flag1": False, "flag2": False}


def make_fc_pattern(kws):
    """Fully-connected clique over kws."""
    return [_edge(kws[i], kws[j])
            for i in range(len(kws)) for j in range(i + 1, len(kws))]


def make_sf_pattern(kws, m=BA_M, seed=SEED):
    """Barabasi-Albert scale-free graph (m=2 preferential attachment)."""
    n   = len(kws)
    rng = random.Random(seed)
    adj = {i: set(range(m + 1)) - {i} for i in range(m + 1)}
    for new in range(m + 1, n):
        nodes   = list(adj)
        degrees = [len(adj[v]) for v in nodes]
        total   = sum(degrees)
        targets = set()
        while len(targets) < m:
            r = rng.random() * total
            cum = 0
            for v, d in zip(nodes, degrees):
                cum += d
                if r <= cum:
                    targets.add(v)
                    break
        adj[new] = targets.copy()
        for t in targets:
            adj[t].add(new)
    edges = set()
    for u, nbrs in adj.items():
        for v in nbrs:
            edges.add((min(u, v), max(u, v)))
    return [_edge(kws[i], kws[j]) for i, j in sorted(edges)]


def make_mesh_pattern(kws, k=MESH_K):
    """Ring-lattice circulant: each node connects to k//2 neighbours per side."""
    n    = len(kws)
    half = k // 2
    edges = set()
    for i in range(n):
        for delta in range(1, half + 1):
            j = (i + delta) % n
            edges.add((min(i, j), max(i, j)))
    return [_edge(kws[i], kws[j]) for i, j in sorted(edges)]


# ── Timed execution ───────────────────────────────────────────────────────────

def run_timed(fn, *args, timeout=TIMEOUT_S, **kwargs):
    box = [None]; exc = [None]
    def _t():
        try:
            box[0] = fn(*args, **kwargs)
        except Exception as e:
            exc[0] = e
    t  = threading.Thread(target=_t, daemon=True)
    t0 = time.perf_counter()
    t.start()
    t.join(timeout)
    elapsed = time.perf_counter() - t0
    if t.is_alive():
        return None, elapsed, True
    if exc[0]:
        raise exc[0]
    return box[0], elapsed, False


# ── Shared algorithm-execution core ──────────────────────────────────────────

def _execute_algorithms(objects_sample, pattern):
    """
    Build indexes for objects_sample and run MPJ / MSJ / ESPM against pattern.

    Returns (results_dict, t_ilq, ilq_params). Shared by run_one() and
    run_experiment() so both report identical timing/printing behaviour.
    """
    n_db  = len(objects_sample)
    ilq_p = get_ilq_params(n_db)

    inv_idx = build_inverted_index(objects_sample)
    grid    = GridIndex(objects_sample, UPPER_DEG)

    t0    = time.perf_counter()
    ilq   = build_ilq(objects_sample,
                      split_thresh=ilq_p["split"],
                      lmin=ilq_p["lmin"], lmax=ilq_p["lmax"])
    t_ilq = time.perf_counter() - t0
    print(f"  IL-Quadtree build: {t_ilq:.3f}s")

    results = {}
    for algo, fn, kw, timeout in [
        ("MPJ",  run_mpj,  {"grid": grid, "max_matches": MAX_MATCHES,
                             "dist_mode": "euclidean"}, MPJ_TIMEOUT),
        ("MSJ",  run_msj,  {"grid": grid, "max_matches": MAX_MATCHES,
                             "dist_mode": "euclidean"}, TIMEOUT_S),
        ("ESPM", run_espm, {"max_matches": MAX_MATCHES, "verbose": False},
                             ESPM_TIMEOUT),
    ]:
        print(f"  [{algo}] ...", end="", flush=True)
        if algo in ("MPJ", "MSJ"):
            m, elapsed, to = run_timed(fn, objects_sample, inv_idx, pattern, **kw,
                                       timeout=timeout)
        else:
            m, elapsed, to = run_timed(fn, objects_sample, pattern, ilq, **kw,
                                       timeout=timeout)

        paper = "ICDE 2018" if algo != "ESPM" else "TKDE 2020"
        if to:
            results[algo] = {"time_s": elapsed, "matches": None,
                             "timed_out": True, "paper": paper}
            print(f"  TIMED OUT (>{timeout}s)")
        else:
            n = len(m) if m is not None else 0
            cap = " (cap)" if n >= MAX_MATCHES else ""
            results[algo] = {"time_s": elapsed, "matches": n,
                             "timed_out": False, "paper": paper}
            print(f"  {n}{cap}  {elapsed:.4f}s")

    return results, t_ilq, ilq_p


# ── Core run function (topology shapes the query only) ───────────────────────

def run_one(objects_sample, top_kws, topology):
    """
    Run all three algorithms on objects_sample.

    objects_sample : dict {oid: {lon, lat, keywords}} (already sampled)
    top_kws        : list of keyword strings (len = n_query)
    topology       : 'fully_connected' | 'scale_free' | 'mesh'  (query shape)

    Returns (results_dict, meta_dict).
    results_dict   : {'MPJ': {...}, 'MSJ': {...}, 'ESPM': {...}}
    """
    n_db = len(objects_sample)
    n_q  = len(top_kws)

    pattern = build_shape_pattern(top_kws, topology)
    n_edges = len(pattern)
    objs_kw = n_db // max(1, n_q)

    print(f"\n  DB={n_db:,}  Q={n_q}  topo={topology}  edges={n_edges}  "
          f"{objs_kw} obj/kw  timeout={TIMEOUT_S}s")

    results, t_ilq, ilq_p = _execute_algorithms(objects_sample, pattern)

    return results, {
        "n_db": n_db, "n_query": n_q, "n_edges": n_edges,
        "objs_kw": objs_kw, "t_ilq": t_ilq, "ilq_params": ilq_p,
        "topology": topology,
    }


# ── Unified experiment entry point ───────────────────────────────────────────
#
# run_experiment() generalizes run_one(): instead of hard-coding "load this
# region's cache, sample by single-keyword strata, build a query pattern over
# the same top keywords", it takes the *whole* experimental matrix as
# parameters -- including, symmetrically, a *database* shape -- and derives
# the query as an actual subgraph of the sampled database's own keywords.

REGIONS = ("maryland", "brazil", "synthetic")
SHAPES  = ("fully_connected", "scale_free", "mesh")

SYNTHETIC_LAT_RANGE = (38.0, 39.0)     # 1 deg x 1 deg box (~111km x 87km at 38N)
SYNTHETIC_LON_RANGE = (-77.0, -76.0)
SYNTHETIC_N_KEYWORDS = 100             # keyword classes available to draw on

_PATTERN_BUILDERS = {
    "fully_connected": make_fc_pattern,
    "scale_free":      make_sf_pattern,
    "mesh":            make_mesh_pattern,
}


def build_shape_pattern(kws, shape):
    """Build a query/db edge-pattern over `kws` matching `shape`."""
    try:
        builder = _PATTERN_BUILDERS[shape]
    except KeyError:
        raise ValueError(f"Unknown shape {shape!r}; expected one of {SHAPES}")
    return builder(kws)


def _generate_synthetic_objects(n, n_kw=SYNTHETIC_N_KEYWORDS, seed=SEED):
    """
    Uniform-random synthetic spatial objects, one keyword class per object
    (round-robin assignment) -- the same generative model used by the
    original synthetic benchmarks (`benchmark/db_size_sweep.py`), just with
    `keywords` stored as a set so it's drop-in compatible with
    get_top_keywords() / sample_objects() / sample_by_shape().
    """
    rng  = random.Random(seed)
    kws  = [f"class_{i:02d}" for i in range(n_kw)]
    objs = {}
    for oid in range(n):
        lat = rng.uniform(*SYNTHETIC_LAT_RANGE)
        lon = rng.uniform(*SYNTHETIC_LON_RANGE)
        objs[oid] = {"lon": lon, "lat": lat, "keywords": {kws[oid % n_kw]}}
    return objs


def load_region_objects(region, pool_size=50_000, seed=SEED):
    """
    Return the full source object pool for `region`.

    region    : 'maryland' | 'brazil' | 'synthetic'
    pool_size : objects to generate for 'synthetic' (ignored for real regions,
                which always return their full cached pool).
    """
    if region == "synthetic":
        return _generate_synthetic_objects(pool_size, seed=seed)
    if region in ("maryland", "brazil"):
        return load_cache(region)
    raise ValueError(f"Unknown region {region!r}; expected one of {REGIONS}")


def sample_by_shape(objects, top_kws, target_n, shape, seed=SEED):
    """
    Stratified sample of target_n objects, bucketed by the *edges* of the
    db_shape pattern over top_kws -- the database-side analogue of how
    make_fc/sf/mesh_pattern() shape the query.

    Each object is assigned to the first shape-edge (ka, kb) for which it
    carries *both* endpoint keywords (so the sampled DB's keyword-pair
    composition reflects the requested shape: fully_connected draws evenly
    across all C(k,2) pairs, mesh concentrates on its k=4 ring-lattice pairs,
    scale_free concentrates around its hub keywords' pairs). Objects that
    don't satisfy any edge fall back to single-keyword buckets (as in
    sample_objects()), then to an unmatched remainder -- so every object in
    `objects` is still eligible and target_n is always met when available.
    """
    if len(objects) <= target_n:
        return {i: obj for i, obj in enumerate(objects.values())}

    rng     = random.Random(seed)
    pattern = build_shape_pattern(top_kws, shape)
    edges   = [(e["keyword_a"], e["keyword_b"]) for e in pattern]

    edge_buckets = {e: [] for e in edges}
    kw_buckets   = {kw: [] for kw in top_kws}
    remainder    = []

    for oid, obj in objects.items():
        kws    = obj["keywords"]
        placed = False
        for ka, kb in edges:
            if ka in kws and kb in kws:
                edge_buckets[(ka, kb)].append(oid)
                placed = True
                break
        if not placed:
            for kw in top_kws:
                if kw in kws:
                    kw_buckets[kw].append(oid)
                    placed = True
                    break
        if not placed:
            remainder.append(oid)

    n_buckets = max(1, len(edges))
    per_edge  = max(1, target_n // n_buckets)
    selected  = []
    for e in edges:
        bkt = list(edge_buckets[e])
        rng.shuffle(bkt)
        selected.extend(bkt[:per_edge])

    extras = []
    for e in edges:
        extras.extend(edge_buckets[e][per_edge:])
    for kw in top_kws:
        extras.extend(kw_buckets[kw])
    extras.extend(remainder)
    rng.shuffle(extras)

    need = target_n - len(selected)
    selected.extend(extras[:need])
    selected = selected[:target_n]

    return {i: objects[oid] for i, oid in enumerate(selected)}


def restrict_to_top_labels(objects, n_labels):
    """
    Restrict `objects` so that only the n_labels most frequent keyword labels
    survive: keep objects carrying at least one of those labels, with each
    object's keyword set intersected down to that label set (so the result
    truly contains at most n_labels unique labels, not just n_labels *common*
    ones among many).

    This must run BEFORE size-based sampling (sample_by_shape /
    sample_objects) -- restricting an already-small db_size sample to
    n_labels would usually starve most labels down to near-zero objects,
    whereas restricting the full source pool first preserves enough objects
    per surviving label for stratified sampling to work properly.
    """
    top = set(get_top_keywords(objects, n_labels))
    restricted = {}
    i = 0
    for obj in objects.values():
        kws = obj["keywords"] & top
        if kws:
            restricted[i] = {**obj, "keywords": kws}
            i += 1
    return restricted


# ── Query findability search ─────────────────────────────────────────────────
#
# "Findability" = a proxy for how easy or hard a query pattern is to satisfy
# against a given database.  Running the full MPJ/MSJ/ESPM join just to
# *check* whether a candidate pattern is findable would defeat the purpose
# (that join is the expensive thing we're benchmarking).  Instead we reuse the
# same per-edge candidate-pair counting that MPJ/MSJ already do for
# star-pruning (find_candidate_pairs) as a cheap proxy: the minimum, across
# all edges, of the edge's spatially-valid candidate-pair count.
#
# NOTE ON THE METRIC'S INTERPRETATION
# ------------------------------------
# The minimum e-match count is NOT an upper bound on the number of complete
# matches.  One candidate pair (o_a, o_b) for edge (vi, vj) can participate
# in many different full assignments (one per compatible completion of the
# remaining query nodes), so the actual match count can and does exceed the
# min-edge count.  Empirically, violations of the "upper bound" interpretation
# occur in ~40 % of random-pattern tests (e.g. estimate=28 yet actual=1,295
# for a Q=5 mesh pattern on a 1,000-object Maryland sample).
#
# What the metric *does* guarantee:
#   • estimate = 0  ⟹  pattern has zero matches (necessary condition).
#   • higher estimate  →  more "spatial slack" in the tightest edge  →  query
#     is generally more matchable, correlating (not bounding) match count.
#
# Use the score as a relative indicator of pattern difficulty, not as a count.

MAX_FINDABILITY_ATTEMPTS = 10


def estimate_query_findability(objects_sample, pattern, inv_idx, grid,
                                dist_mode="euclidean", abort_below=None):
    """
    Findability proxy for `pattern` against `objects_sample`: the minimum,
    across all edges, of the edge's spatially-valid candidate-pair count
    (find_candidate_pairs — the same e-match counting MPJ/MSJ use for
    star-pruning).

    Returns 0 when any edge has zero candidates (pattern is definitely
    infeasible).  A higher value indicates more spatial slack in the tightest
    edge and correlates with a more matchable query, but is NOT an upper bound
    on the full match count (one candidate pair can participate in many full
    assignments; empirically the actual match count often exceeds this value).

    abort_below, if given, lets a search loop bail out early once the running
    minimum falls to/below a value it already knows it can't beat — without
    this, scoring a large FC pattern (e.g. Q=60 → 1,770 edges) would scan
    every edge even when the first few already prove it's a loser.
    """
    if not pattern:
        return len(objects_sample)
    best_min = None
    for edge in pattern:
        n = len(find_candidate_pairs(objects_sample, inv_idx, edge,
                                     grid=grid, dist_mode=dist_mode))
        best_min = n if best_min is None else min(best_min, n)
        if abort_below is not None and best_min <= abort_below:
            return best_min
    return best_min


def find_findable_query(objects_sample, candidate_kws, query_size, query_shape,
                        target, inv_idx, grid, seed=SEED,
                        max_attempts=MAX_FINDABILITY_ATTEMPTS):
    """
    Search for a query_size-node, query_shape pattern (drawn from
    candidate_kws, the most frequent keywords in objects_sample) whose
    estimate_query_findability() reaches `target`.

    Strategy: the *frequency-ranked* top-query_size keywords are tried first
    (the natural baseline), then up to (max_attempts - 1) random
    reorderings/resamplings of the candidate pool — reordering changes which
    keyword-pairs become edges under a fixed shape (make_sf/mesh_pattern wire
    edges by list position), so different orderings of the same keyword set
    can land the pattern's edges on far denser or sparser keyword-pairs.

    All max_attempts are always evaluated so that the returned estimate is
    the true best found in the search, independent of whether and when the
    target was first reached.  This ensures the estimate is a stable
    characteristic of the (db, query_size, query_shape) configuration rather
    than an artifact of how easy the target happened to be to achieve.

    Returns (keywords, pattern, estimate, achieved: bool).
    """
    import warnings
    rng  = random.Random(seed)
    pool = list(candidate_kws)
    if len(pool) < query_size:
        warnings.warn(
            f"find_findable_query: only {len(pool)} unique keywords available "
            f"but query_size={query_size}; padding with repeated keywords "
            f"creates self-edges (keyword_a == keyword_b) that inflate "
            f"candidate-pair counts and produce a degenerate pattern.",
            UserWarning, stacklevel=2,
        )
        pool = pool + pool[:max(0, query_size - len(pool))]

    best = None  # (estimate, kws, pattern)
    for attempt in range(max_attempts):
        if attempt == 0:
            kws = pool[:query_size]                      # frequency-ranked baseline
        else:
            kws = rng.sample(pool, min(query_size, len(pool)))
            if len(kws) < query_size:
                kws = kws + pool[:query_size - len(kws)]
            rng.shuffle(kws)                             # reorder -> different edges

        pattern   = build_shape_pattern(kws, query_shape)
        abort_at  = (best[0] if best is not None else None)
        estimate  = estimate_query_findability(objects_sample, pattern, inv_idx, grid,
                                                abort_below=abort_at)

        if best is None or estimate > best[0]:
            best = (estimate, kws, pattern)

    estimate, kws, pattern = best
    return kws, pattern, estimate, (estimate >= target)


def run_experiment(region, db_size, db_shape, query_size, query_shape,
                   db_n_labels=None, query_findability_score=None, seed=SEED):
    """
    Single entry point for the full real/synthetic SPM benchmark matrix.

        run_experiment("maryland", 10_000, "mesh", 20, "scale_free")

    region      : 'maryland' | 'brazil' | 'synthetic' -- which OSM cache (or
                  synthetic generator) supplies the source object pool
    db_size     : number of objects to draw into the database sample
    db_shape    : 'fully_connected' | 'scale_free' | 'mesh' -- shapes the
                  keyword-pair edge set used to stratify *which* objects are
                  selected into the database (see sample_by_shape())
    query_size  : number of query-pattern nodes (keywords)
    query_shape : 'fully_connected' | 'scale_free' | 'mesh' -- shapes the
                  query pattern, which is (by default) drawn as an actual
                  subgraph over the sampled database's own most-frequent
                  keywords (so the query is guaranteed to be answerable
                  against data that actually exists in this specific DB
                  sample)
    db_n_labels : if given, restrict the source pool to only its `db_n_labels`
                  most frequent keyword labels *before* size-sampling (see
                  restrict_to_top_labels() -- doing this after sampling would
                  usually starve most labels to near-zero objects). Useful for
                  studying how label diversity affects join cost independent
                  of DB size/shape.
    query_findability_score :
                  if given, search for a query_shape pattern whose estimated
                  match ceiling reaches at least this many candidate matches
                  (see find_findable_query() / estimate_query_findability()
                  -- a cheap proxy reusing MPJ/MSJ's own e-match counting,
                  since running the full join just to test findability would
                  defeat the purpose). Typical useful range is small, e.g.
                  0-20: real spatial patterns rarely have many simultaneous
                  matches. If no candidate reaches the target (e.g. a
                  60-node query with a target of 20 -- vanishingly unlikely
                  for any real spatial data), a warning is printed and the
                  best pattern found is used instead, so the experiment still
                  runs.

    Returns (results, meta) in the same shape as run_one():
        results : {'MPJ': {...}, 'MSJ': {...}, 'ESPM': {...}}
        meta    : dict of run parameters/timings, including `region`,
                  `db_shape`, `query_shape`, `db_n_labels`,
                  `query_findability_target`/`_estimate`/`_achieved`
                  (in addition to run_one()'s keys)
    """
    if region not in REGIONS:
        raise ValueError(f"Unknown region {region!r}; expected one of {REGIONS}")
    if db_shape not in SHAPES or query_shape not in SHAPES:
        raise ValueError(f"shapes must be one of {SHAPES}")

    # 1. Load the region's source graph (or generate enough synthetic nodes).
    pool_size   = max(db_size * 2, 2_000)             # only matters for synthetic
    all_objects = load_region_objects(region, pool_size, seed=seed)

    # 1b. Optionally collapse the source pool down to its db_n_labels most
    #     frequent labels FIRST -- before any size-based sampling -- so every
    #     surviving label still has enough objects to stratify properly.
    if db_n_labels is not None:
        before = len(all_objects)
        all_objects = restrict_to_top_labels(all_objects, db_n_labels)
        print(f"  db_n_labels={db_n_labels}: source pool restricted from "
              f"{before:,} to {len(all_objects):,} objects "
              f"(only the top-{db_n_labels} most frequent labels survive)")
        if len(all_objects) < db_size:
            print(f"  WARNING: only {len(all_objects):,} objects remain after "
                  f"restricting to {db_n_labels} labels -- fewer than the "
                  f"requested db_size={db_size:,}; the database will be "
                  f"smaller than requested.")

    # 2. Shape + size the database: a keyword pool wide enough to stratify
    #    db_size objects across db_shape's edge set, then sample by shape.
    pool_n    = db_n_labels if db_n_labels is not None else max(query_size, 20)
    pool_kws  = get_top_keywords(all_objects, pool_n)
    db_sample = sample_by_shape(all_objects, pool_kws, db_size, db_shape, seed=seed)

    # 3. Derive the query as an actual subgraph of the sampled database: its
    #    most frequent keywords, connected per query_shape. If a findability
    #    target was given, search among keyword selections/orderings for one
    #    that plausibly clears it (see find_findable_query()); otherwise just
    #    take the literal frequency-ranked top-query_size keywords.
    candidate_kws = get_top_keywords(db_sample, max(query_size * 3, query_size))
    findability_meta = {"query_findability_target": query_findability_score,
                         "query_findability_estimate": None,
                         "query_findability_achieved": None}

    if len(candidate_kws) < query_size:
        print(f"  WARNING: only {len(candidate_kws)} unique keywords available "
              f"in the sampled database (requested query_size={query_size}) "
              f"-- the query pattern will be smaller than requested.")

    if query_findability_score is not None:
        inv_idx_q = build_inverted_index(db_sample)
        grid_q    = GridIndex(db_sample, UPPER_DEG)
        query_kws, pattern, estimate, achieved = find_findable_query(
            db_sample, candidate_kws, query_size, query_shape,
            query_findability_score, inv_idx_q, grid_q, seed=seed)
        findability_meta["query_findability_estimate"] = estimate
        findability_meta["query_findability_achieved"] = achieved
        if achieved:
            print(f"  query_findability_score={query_findability_score}: "
                  f"found a {query_shape} Q={query_size} pattern with an "
                  f"estimated match ceiling of {estimate} (target met)")
        else:
            print(f"  WARNING: query_findability_score={query_findability_score} "
                  f"could not be achieved for a {query_size}-node {query_shape} "
                  f"query -- the best candidate found has an estimated match "
                  f"ceiling of only {estimate} (the minimum, across the "
                  f"pattern's {len(pattern)} edges, of spatially-valid "
                  f"candidate-pair counts -- a complete match needs every "
                  f"edge satisfied at once, so the true count can only be "
                  f"lower). This combination is likely infeasible for real "
                  f"spatial data; consider a smaller query_size and/or a "
                  f"lower query_findability_score. Proceeding with the best "
                  f"pattern found -- expect 0 or very few matches.")
    else:
        query_kws = candidate_kws[:query_size]
        pattern   = build_shape_pattern(query_kws, query_shape)

    n_db    = len(db_sample)
    n_q     = len(query_kws)
    n_edges = len(pattern)
    objs_kw = n_db // max(1, n_q)

    print(f"\n  region={region}  DB={n_db:,} (shape={db_shape}"
          f"{f', {db_n_labels} labels' if db_n_labels is not None else ''})  "
          f"Q={n_q} (shape={query_shape})  edges={n_edges}  "
          f"{objs_kw} obj/kw  timeout={TIMEOUT_S}s")

    results, t_ilq, ilq_p = _execute_algorithms(db_sample, pattern)

    return results, {
        "region": region, "n_db": n_db, "n_query": n_q, "n_edges": n_edges,
        "objs_kw": objs_kw, "t_ilq": t_ilq, "ilq_params": ilq_p,
        "db_shape": db_shape, "query_shape": query_shape,
        "db_n_labels": db_n_labels, "query_keywords": query_kws,
        **findability_meta,
    }
