# Fix Plan

Companion to `CODE_AUDIT_REPORT.md`. Nothing here has been applied yet — this is a prioritized checklist for explicit approval before any changes are made.

## Must Fix Before Review

1. **Git safety net.** The repo root is currently `C:\Users\arjun` (the whole user profile), the working branch `feature/initial-platform` has 0 commits, and the entire repo history is 2 commits. There is no real version-control backup of this work. Initialize/scope a dedicated git repo to `umdGeospatial/` and commit the current state before anything else happens to these files.
2. **Brazil OSM cache mojibake.** `benchmark_osm/brazil/osm_cache.pkl` has corrupted UTF-8 in Portuguese names (`pra�a` instead of `praça`). Any Brazil result that depends on keyword/name matching should be treated as suspect until this is re-downloaded or re-decoded.
3. **`task1/task5.py` is an empty file** despite being documented as part of the pipeline. Decide: implement it, or remove it from the README/pipeline list so it stops looking like a silently broken step.
4. **Re-verify query findability before citing it.** One quick test produced the same ceiling estimate (10) across five wildly different target scores on one db/query-size combination. Re-run `find_findable_query()` on at least one different combination to confirm it isn't hitting a hidden cap before any paper-facing table uses findability numbers.

## Should Fix Soon

5. **Soft timeout overruns.** The shared `run_timed`/`_run_timed` pattern (duplicated 6 times) can't kill a running thread, so "timed out at 1800s" rows can show real elapsed times hundreds of seconds past the stated cutoff (confirmed: >2251s against a 1800s timeout). Either fix the enforcement or label every timeout row as "elapsed may exceed timeout."
6. **Stale hardcoded figure data.** `benchmark/make_figure.py`, `benchmark_mesh/make_figure.py`, `benchmark_scale_free/make_figure.py` use hand-transcribed data tables instead of reading the `.md`/`.json` results they cite. They happen to match today, but re-running the underlying sweep won't update the figure. Switch them to read live results like `benchmark_osm/make_figure.py` already does.
7. **`.centroid` vs `representative_point()` for MultiLineString.** `task1/task3.py`, `task1/task4.py`, and `task2/spmbench_database_graph.py` reduce MultiLineString geometry to a centroid, which isn't guaranteed to lie on or near the actual line (e.g. two distant parallel segments → centroid in the gap between them). Switch to `representative_point()` or the midpoint-interpolation approach already used for plain LineString.
8. **Silent exception handling that could hide real failures:**
   - `task1/task4.py: check_relation()` — bare `except Exception: pass` around all QQESPM calls, no per-failure logging.
   - `task1/task1.py: collect_features()` — broad `except Exception` around the initial OSM place query treats network/auth/schema errors identically to "zero results, try expanding."
9. **`task2/query.py` duplicate-node risk.** In the `"random"` `unique_classes_mode` branch, when `num_nodes > len(classes)`, the same underlying database node can be sampled twice under two different query-node IDs, producing a degenerate pattern with no guard against it.

## Nice to Have

10. Centralize the three independent hardcoded `"Monrovia, Maryland, USA"` / `LOCATIONS` copies (`task1/task1.py`, `task2/spmbench_database_graph.py`, `task2/query.py`) into one shared config constant.
11. Deduplicate the six near-identical `run_timed` implementations into one shared utility (this also makes fix #5 a one-place change instead of six).
12. Remove confirmed dead code: unused `os`/`field` imports and write-only `e_counts` dict in `paper2/espm.py`; unused `t_n` in `paper2/espm_simple/esp_m.py`; the confirmed-unreachable fallback branch in `espm.py: _compute_e_matches`.
13. Rename `paper2/main.py`'s `kw_count` variable at its second (int) use site to avoid the dict→int name collision.
14. Reconcile the inconsistent OSM tag vocabularies between `task1/task1.py`'s `POLYGON_TAGS` (includes `"natural"`) and `task2/spmbench_database_graph.py`'s `REGION_TAGS` (doesn't), so the same place produces comparable features from both pipelines.
15. Document why `benchmark_scale_free/common.py` (seed=42) and `benchmark_region2/common.py` (seed+1=43) use different seeds for "the same" scale-free process — or remove the offset if it isn't intentional.
16. Add a root-level `requirements.txt`/`pyproject.toml` covering osmnx/networkx/geopandas/shapely/matplotlib/plotnine for the whole repo (currently only `task1/requirements.txt` exists).

## Questions for Nicole

- **Two different "synthetic" datasets exist** (`benchmark/`'s UK-area box lat[51,52]/lon[−0.5,0.5] vs. `benchmark_osm/common.py`'s DC-area box lat[38,39]/lon[−77,−76]), undocumented as two separate things in either README or SYNC_STATUS. Should one be retired, or should both be kept and clearly distinguished (e.g. renamed)?
- **ESPM measured slower than MPJ/MSJ** in a quick spot-check on real UK patterns (3–17× slower, though all three agreed on correctness). Is this expected/already known (e.g. IL-Quadtree tuning not yet optimized for these dataset sizes), or worth a deeper performance investigation before it appears in any write-up?
- **Match cap (`MAX_MATCHES=10`)** — SYNC_STATUS already flags this as an open decision ("change `MAX_MATCHES = 0` if needed"). Confirming: should the cap stay at 10 for the current round of results, or should headline numbers be regenerated uncapped before the next discussion?
- **`task2/spmbench_database_graph.py` vs `task1/task1.py`** — these are two independent, non-interoperating OSM-extraction pipelines in the same repo with different tag vocabularies and no shared code. Is this intentional (two separate explorations), or should one be deprecated/merged into the other to avoid confusion about which is "the" OSM pipeline?
- **Geographic generality** — every OSM-pipeline script in `task1/`/`task2/` is hardcoded to "Monrovia, Maryland, USA." Is testing a second, different region (e.g. an urban vs. rural place) a priority before the next round of results, to confirm the pipeline genuinely generalizes?
