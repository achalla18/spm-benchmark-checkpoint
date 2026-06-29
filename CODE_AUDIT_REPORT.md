# Code Audit Report

Scope: full repository at `C:\Users\arjun\OneDrive\Desktop\umdGeospatial`. Investigation only — no large rewrites performed. A small number of tiny, throwaway Python snippets were run via `python -c`/heredoc to verify behavior (sample sizes, shape sampling, findability scores, MPJ/MSJ/ESPM agreement); none of them modified any repository file. No fixes were applied except where explicitly noted.

## Executive Summary

- **Is the code reliable enough to generate datasets?** Mostly yes, with caveats. The core size/sampling mechanics (`sample_objects`, `sample_by_shape`) were verified to return exactly the requested count (clamped correctly when the request exceeds the source pool), and shape-based sampling measurably changes the resulting keyword distribution. The three matching algorithms (MPJ, MSJ, ESPM) were verified to agree on match sets across multiple synthetic and real test patterns — this is the single most important finding, because if they disagreed, every benchmark number in the repo would be suspect.
- **Is OSM retrieval trustworthy?** Yes for the live path (verified again in this audit — see OSM section), but the **Brazil cache has a confirmed character-encoding bug** (mojibake in Portuguese names) that was already flagged in `OSM_DATA_VERIFICATION_REPORT.md` and is not yet fixed.
- **Is dataset generation behaving as intended?** Partially. Database size and database shape both work as documented. Query findability is implemented and not a placeholder, but one quick test produced the same ceiling value (10) across wildly different target scores (0, 5, 20, 100, 100,000) for one specific db/query-size combination — this needs independent re-verification on a different dataset before trusting findability numbers in any paper-facing table.
- **Biggest risks, in order:**
  1. **No git safety net.** The git repository root for this work is `C:\Users\arjun` (the entire Windows user profile), not the project folder. The local branch `feature/initial-platform` has zero commits, and the full history of the repo (all refs) is only 2 commits. There is effectively no version-controlled backup of this work right now.
  2. **Zero test files anywhere in the repo**, and only one `requirements.txt` (in `task1/`) despite six-plus directories depending on osmnx/networkx/geopandas/shapely/matplotlib/plotnine. Nothing prevents silent regressions or environment drift.
  3. **Mojibake in the Brazil OSM cache** corrupts non-ASCII keyword matching for that entire region's results.
  4. **Several "claims vs. code" mismatches** in docs and function names (detailed below) — most are not bugs in the sense of "wrong numbers," but they are documentation/comprehension hazards for anyone (including Nicole) reading the README to understand what a script does.
  5. **Soft timeout overruns**: the shared `run_timed`/`_run_timed` helper (duplicated six times across the repo) cannot actually kill a running algorithm thread, so "timed out at 1800s" rows can show real elapsed times well past 1800s (confirmed example: >2251s), making cross-run timing comparisons for timed-out cells unreliable.

## Repository Map

| Area | Files | Role |
|---|---|---|
| Core algorithms | `paper1/spm.py` (MPJ, MSJ), `paper2/espm.py` (ESPM), `paper2/espm_simple/esp_m.py` (alt. ESPM impl.) | Pure-stdlib pattern-matching engines; no external deps |
| CLI runners | `paper1/main.py`, `paper2/main.py`, `paper2/espm_simple/main.py` | Run algorithms against the UK dataset via `--pattern`/`--algo` flags |
| OSM retrieval | `paper1/osmnx_adapter.py` (direct Overpass via `urllib`), `task1/task1.py`–`task1/task5.py` (osmnx-based pipeline), `task2/spmbench_database_graph.py` (osmnx-based graph builder), `benchmark_osm/probe.py` (one-time cache builder) | Real-world data acquisition |
| Dataset generation / sampling | `benchmark_osm/common.py` (`sample_objects`, `sample_by_shape`, `build_shape_pattern`, `run_one`, `run_experiment`, `find_findable_query`) | Core dataset-shaping logic used by the main OSM benchmark suite |
| Real-OSM benchmark sweeps | `benchmark_osm/db_shape_sweep.py`, `benchmark_osm/{maryland,brazil}/{db_size_sweep,query_size_sweep}.py` | Main experiment runners (per README, the "MAIN EXPERIMENT DIRECTORY") |
| Synthetic-only benchmarks (older, independent) | `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, `benchmark_region2/` | Each has its own near-duplicate `_make_objects`/sweep code; does **not** import `benchmark_osm/common.py` |
| Figures | `benchmark_osm/make_figure.py`, `make_db_shape_figure.py`, and one `make_figure.py` per older synthetic family | Plot generation |
| Query graph generation | `task2/query.py` | Samples a small pattern graph from a database graph; has an explicit unimplemented `target_matches` parameter |
| Data caches | `benchmark_osm/{maryland,brazil}/osm_cache.pkl`, `paper1/cache/*.json`, `task1/data/_osmnx_cache/*` | Pickled/JSON Overpass response caches |
| Documentation | `README.md`, `SYNC_STATUS.md`, `paper1/README.md`, `paper2/README.md`, `benchmark_osm/results/summary.md` | Project docs — see Invalid Assumptions for inconsistencies between them |
| Tests | **none found anywhere in the repository** | — |
| Dependency manifests | `task1/requirements.txt` only | No root-level manifest for the rest of the repo |

## Execution Flow

The dataset-generation pipeline that matters for current/future experiments is `benchmark_osm/common.py: run_experiment()`, traced from actual code (not docs):

1. **Acquire region pool** — `load_region_objects(region, pool_size, seed)`. For `region in ("maryland", "brazil")` this calls `load_cache(region)`, which unpickles `benchmark_osm/<region>/osm_cache.pkl` (built once by `probe.py` via real Overpass downloads — see OSM Retrieval Audit). For `region == "synthetic"` it calls the **separate** `_generate_synthetic_objects()`, which places `pool_size` uniform-random points in a 1°×1° box at lat[38,39]/lon[−77,−76] with round-robin `class_00`..`class_99` keywords — this is a *different* synthetic generator from the one used in `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/` (see Invalid Assumptions).
2. **(Optional) Restrict to top-N labels** — `restrict_to_top_labels()`, run before any size sampling so labels aren't starved.
3. **Database size + shape** — `pool_kws = get_top_keywords(...)`, then `sample_by_shape(all_objects, pool_kws, db_size, db_shape, seed)`. Verified directly: requested `db_size` is always returned exactly (clamped to pool size when the pool is smaller), and the resulting keyword-pair composition does shift measurably between `fully_connected`/`mesh`/`scale_free` (see Dataset Generation Audit → Database Shape).
4. **Query size + shape (+ optional findability target)** — `candidate_kws = get_top_keywords(db_sample, ...)`; if `query_findability_score` is set, `find_findable_query()` searches up to 10 keyword orderings for a pattern whose `estimate_query_findability()` (a cheap upper-bound proxy using `find_candidate_pairs`) meets the target; otherwise the literal frequency-ranked top-`query_size` keywords are used and wired per `query_shape` via `build_shape_pattern()`.
5. **Execution** — `_execute_algorithms()` builds `build_inverted_index`, `GridIndex`, and `build_ilq` once, then runs `run_mpj`, `run_msj`, `run_espm` each under `run_timed()` with per-algorithm timeouts (MPJ 300s, MSJ 1800s, ESPM 120s), capped at `MAX_MATCHES=10`.
6. **Output** — sweep scripts (`db_shape_sweep.py`, `{region}/db_size_sweep.py`, `{region}/query_size_sweep.py`) call `run_one()`/`run_experiment()` in loops and write `.json`+`.md` result files under each `results/` directory. `make_figure.py`/`make_db_shape_figure.py` then read those JSON files to render `.png` figures (verified: these two scripts read live JSON; the *older* synthetic-family `make_figure.py` scripts do not — see Dead Code section).

The two earlier "OSM pipeline" entry points (`task1/task1.py` and `task2/spmbench_database_graph.py`) are **not** part of this main flow — they are an independent, earlier exploration of building NetworkX graphs from osmnx features (point/line/polygon graphs, topology edges), and do not feed into `benchmark_osm/`'s pickled caches or sweep scripts at all. Anyone reading the README's single "OSM data pipeline" section could reasonably believe there is one pipeline; there are actually two unrelated ones.

## OSM Retrieval Audit

This was independently re-verified in this audit (live Overpass call + cache spot-check) and matches the existing `OSM_DATA_VERIFICATION_REPORT.md` conclusions:

- **Real, not synthetic.** `paper1/osmnx_adapter.py` POSTs raw Overpass QL directly to `https://overpass-api.de/api/interpreter`; `task1/task1.py` and `task2/spmbench_database_graph.py` use the `osmnx` library, which calls Overpass internally. No code path generates fake OSM-shaped data and presents it as real.
- **Cached after first download.** `benchmark_osm/probe.py` downloads once per region and pickles to `osm_cache.pkl`; all sweep scripts read the cache, not the network, on every subsequent run.
- **No API key needed/used.** Overpass's public instance requires none; no secrets, `.env` files, or credentials were found anywhere in the OSM-related code (re-checked in this audit).
- **Synthetic data is never mixed into a real-region cache** — verified again by reading `common.py`'s region dispatch (`load_region_objects`): `"synthetic"` is a fully separate code path from `"maryland"`/`"brazil"`.
- **Confirmed defect (carried over from the prior verification report, still unfixed):** `benchmark_osm/brazil/osm_cache.pkl` contains mojibake in Portuguese names (e.g. `col�gio`, `pra�a` instead of `colégio`, `praça`) — a real encoding bug in the cached data, not evidence of fake data.
- **Confirmed weakness (carried over, still unfixed):** `paper1/osmnx_adapter.py` disables TLS certificate verification (`ssl.CERT_NONE`). The comment says this was needed for a specific sandboxed environment's SSL-inspecting proxy; it was not needed in this session's live test.
- **New finding this audit:** `task1/task1.py`'s `get_features_from_bbox()` fallback branch passes bbox arguments positionally as `(north, south, east, west)` to match osmnx's pre-2.0 signature, guarded only by `inspect.signature()` on the *current* osmnx version's *parameter names* — if a future osmnx version keeps the same parameter names but reorders them, this would silently pass a malformed bbox to Overpass with no error. Low likelihood, not currently triggered, but brittle.
- **New finding this audit:** `task1/task1.py`'s bbox auto-expansion loop (`MAX_EXPANSION_STEPS=8`, `EXPANSION_GROWTH=1.75`) has no upper clamp on the resulting bbox size or latitude bounds — worst case it could request a bbox ~318× the original area from Overpass. Not observed to trigger in practice (Monrovia, MD reaches its 100-feature target well before 8 expansions), but there's no safeguard if it ever does.

## Dataset Generation Audit

### Geographic Region
- **Status: Working**, for the two real regions and the synthetic fallback, but **the "synthetic region" concept is ambiguous across the codebase** (see Invalid Assumptions — two different synthetic generators exist under the same word "synthetic").
- **Evidence:** `load_region_objects()` dispatches correctly on `region` string; `maryland`/`brazil` caches contain genuinely different, geographically distinct data (verified via direct pickle inspection: Maryland coordinates cluster around DC suburbs, Brazil around São Paulo).
- **Bugs/risks:** None in the dispatch logic itself. Risk is purely a documentation/naming one.
- **Recommended fix:** Rename or namespace the two synthetic generators (e.g. `synthetic_uk` vs `synthetic_dc`) so "synthetic" is never ambiguous in code or docs.

### Database Size
- **Status: Working**, verified directly in this audit.
- **Evidence:** Ran `sample_objects()`/`sample_by_shape()` against the real 69,103-object Maryland cache with requested sizes 0, 1, 50, 1,000, 10,000, and 200,000 (more than the pool). Actual returned size matched the request exactly in every case, including correct clamping to the full pool size (69,103) when the request exceeded it. No off-by-one errors found.
- **Bugs/risks:** None found in the sampling function itself. The only related risk is the **soft-timeout overrun** described under Bugs Found — at large sizes (50,000) some algorithm runs exceed their declared timeout by hundreds of seconds before the thread join returns, so size-vs-time tables for timed-out cells are not exactly comparable across runs.
- **Recommended fix:** None needed for sizing logic. See Bugs Found for the timeout-overrun fix.

### Database Shape
- **Status: Working, but with a measurable rather than dramatic effect.**
- **Evidence:** Directly sampled 2,000 objects from the Maryland pool under all three shapes (`fully_connected`, `mesh`, `scale_free`) with the same seed and top-20 keyword pool. The top-5 keyword-pair counts shifted between shapes (e.g. `platform`: 294 under fully_connected vs. 246 under mesh vs. 217 under scale_free; `mesh` introduced `bench`/`church` into its top-5 where `fully_connected` did not). This confirms `sample_by_shape()` is not a no-op and is intentionally controlled, not random per the README's claim.
- **Bugs/risks:** The effect size is real but moderate at this sample size; whether it's "different enough" to support the paper's shape-comparison claims should be judged against the actual experiment's `db_n_labels`/`db_size`/keyword-pool parameters, not just this audit's quick check.
- **Recommended fix:** None required; consider documenting the magnitude of shape effect (e.g. a keyword-pair-distribution table) alongside the existing shape sweep results so readers can judge it isn't a marginal artifact.

### Query Size
- **Status: Working.**
- **Evidence:** `build_shape_pattern()`/pattern builders (`make_fc_pattern`, `make_sf_pattern`, `make_mesh_pattern`) correctly scale edge count with `query_size` (`C(Q,2)` for fully_connected, `Q*k/2` for mesh, `Q-m` + preferential attachment for scale_free) — confirmed by the independent algorithm-audit subagent re-deriving edge counts for Q=20/40/60 and finding them internally consistent (and matching the hardcoded reference table in `benchmark_mesh/query_size_sweep.py`, itself flagged separately as a staleness risk).
- **Bugs/risks:** `find_findable_query()` pads the candidate keyword pool with repeats (`pool + pool[:...]`) if there aren't enough unique keywords for the requested `query_size` — this means a "Q=60" pattern could in principle reuse the same keyword as two different query nodes if the database is keyword-poor. Not observed at the sizes used in committed results (db sizes used are keyword-rich enough), but not guarded against either.
- **Recommended fix:** Add an explicit warning (the code already warns for `candidate_kws < query_size` in `run_experiment()`, but not inside `find_findable_query()`'s own padding step) when keyword padding/repetition occurs.

### Query Shape
- **Status: Working** — verified no copy-paste bugs across the entire mesh/scale_free/fully_connected family of duplicated benchmark directories (`benchmark_mesh`, `benchmark_scale_free`, `benchmark_region2/{mesh,scale_free,fully_connected}` all import and call the topology builder matching their own directory name).
- **Evidence:** Independent subagent re-derivation of edge sets for ring-lattice (mesh, k=4), Barabási-Albert (scale_free, m=2), and clique (fully_connected) patterns confirmed each produces geometrically/structurally distinct patterns, not relabeled copies of one shape.
- **Bugs/risks:** `benchmark_scale_free/common.py` seeds its BA construction with `random.Random(seed)` (seed=42) while `benchmark_region2/common.py`'s equivalent uses `random.Random(seed + 1)` (effectively 43) — an undocumented seed offset between two files that both claim to build "the same" scale-free process. Likely an intentional decorrelation choice but reads exactly like an accidental off-by-one to anyone unfamiliar with the intent.
- **Recommended fix:** Add a one-line comment at the `seed + 1` site explaining why it's deliberately offset (or remove the offset if it isn't).

### Query Findability Score
- **Status: Partial / needs independent re-verification.**
- **Evidence:** The mechanism is genuinely implemented, not a placeholder: `estimate_query_findability()` computes a real upper bound (minimum, across pattern edges, of `find_candidate_pairs()` counts — the same function the join algorithms use internally for star-pruning), and `find_findable_query()` does try up to 10 different keyword orderings/samples, tracking and returning the best found. This is not fake-metric code.
- However, a direct test in this audit — `find_findable_query(db_sample=1000 Maryland objects, query_size=10, shape="fully_connected", seed=42)` — returned the **same estimate (10)** for target scores of 0, 5, 20, 100, and 100,000. For very low targets (0, 5) this is expected (10 ≥ target, achieved on the first/baseline attempt). But for high targets (100, 100,000) the function correctly reports `achieved=False`, yet the **best estimate found across all 10 random attempts never exceeded 10** — worth independently re-checking whether 10 happens to be a true structural ceiling for this specific db/query combination (plausible — fully_connected Q=10 has 45 simultaneous edge constraints, which is genuinely hard to satisfy with many candidate pairs) or whether the search is failing to explore effectively. The coincidence that this ceiling (10) matches the unrelated `MAX_MATCHES=10` constant used elsewhere in the codebase is very likely just that — a coincidence, since `estimate_query_findability()`'s code path never reads `MAX_MATCHES` — but it is exactly the kind of coincidence that should be double-checked with a different `query_size`/db combination before being trusted in a paper-facing table.
- **Bugs/risks:** None confirmed; flagging as a verification gap, not a bug.
- **Recommended fix:** Before using `query_findability_score` results in any reported experiment, re-run `find_findable_query()` on at least one other db/query-size combination and confirm the returned estimate varies meaningfully with `query_size` and `db_size` (it should, structurally) rather than clustering suspiciously near 10.

## Bugs Found

| Severity | File / Function | What's wrong | Evidence | Suggested fix |
|---|---|---|---|---|
| **Critical** | Project-level (git) | The git repository root is `C:\Users\arjun` (entire user profile), not the project folder; the working branch has 0 commits; full repo history is 2 commits total | `git rev-parse --show-toplevel` → `C:/Users/arjun`; `git log` → "does not have any commits yet"; `git rev-list --all --count` → `2` | Initialize a dedicated git repo scoped to `umdGeospatial/` (or fix the existing repo's root) and commit current work immediately — there is no real version-control safety net right now |
| **High** | `benchmark_osm/brazil/osm_cache.pkl` | Portuguese names mojibake'd (`pra�a` instead of `praça`) — breaks keyword matching on accented names for the entire Brazil region | Verified by direct pickle inspection (carried over from `OSM_DATA_VERIFICATION_REPORT.md`) | Re-download or re-decode the cache with correct UTF-8 handling, then re-run any Brazil result that depends on name-derived keywords |
| **High** | `task1/task5.py` | File is empty (one blank line) despite being documented as part of the task1–task5 pipeline | Direct file read confirms 1 blank line, no code | Either implement it or remove it from the documented pipeline/README so it stops looking like a silently-broken step |
| **Medium** | All 6 duplicated `run_timed`/`_run_timed` helpers (`paper1`-adjacent benchmark scripts, `benchmark_osm/common.py`, etc.) | Cannot kill the worker thread on timeout; measured `elapsed` can exceed the declared timeout by hundreds of seconds | `benchmark_mesh/results/db_size_50k.md`: MPJ row at DB=10,000 shows `>2251s` against a stated 1800s timeout | Either accept and clearly label "elapsed may exceed timeout" in all result tables, or switch to a process-based (killable) worker for true enforcement |
| **Medium** | `task2/spmbench_database_graph.py: _to_points()` and `task1/task3.py`/`task4.py`'s `representative_point()` for `MultiLineString` | Uses `.centroid` instead of Shapely's `representative_point()`; a MultiLineString's centroid is not guaranteed to lie on or near the geometry (e.g. two distant parallel segments → centroid lands in the empty gap between them) | Confirmed by reading the geometry-reduction code in both files; inconsistent with the `LineString` branch, which correctly uses `interpolate(0.5, normalized=True)` | Use `representative_point()` (or the same midpoint-interpolation approach already used for plain `LineString`) for `MultiLineString` too |
| **Medium** | `task1/task4.py: check_relation()` | Bare `except Exception: pass` swallows ALL QQESPM-library failures with no per-call logging; only visible via an aggregate `method_used` field | Confirmed by reading the function; comment justifies it generically ("can break on Shapely 2.x for one relation") with no per-failure record | Log (don't just silently fall back) every QQESPM exception so a systematic library failure is visible, not just inferred from aggregate stats |
| **Medium** | `task1/task1.py: collect_features()` | `except Exception as exc: logger.warning(...)` around the *entire* initial OSM place-query swallows network errors, auth errors, and bad-tag-schema errors identically to "not enough results," then silently falls through to bbox expansion | Confirmed by reading the function | Distinguish "got 0 results, try expanding" from "the query itself failed" (e.g. re-raise on non-osmnx exceptions) |
| **Medium** | `task2/query.py: generate_query_graph()`, `"random"` branch | When `num_nodes > len(classes)`, can sample the **same underlying database node twice** under two different query-node IDs, producing a degenerate query pattern with no guard against it | Confirmed by reading lines ~81-83: `chosen` allows repeated classes; `sampled` then independently re-samples a node per chosen class, which can coincide for single-member classes | Deduplicate `sampled` by `db_id` before building `Q`, or raise/warn if a duplicate is produced |
| **Low** | `task1/task2.py` (and equivalently `task3.py`/`task4.py`) `make_knn_edges`/edge-building | Deduplicating undirected KNN edges by unordered pair means actual node degree can be below the claimed `k` (docstring says "connects each point to its 5 nearest neighbors," but a neighbor link "claimed" by one side first can leave the other side under-connected) | Confirmed by reading the dedup logic | Either accept and document that degree is "≤k, not exactly k," or build edges symmetrically without first-claim drop |
| **Low** | `paper2/espm.py` | Unused imports (`os`; `field` from `dataclasses`); write-only `e_counts` dict (populated, never read); a `_compute_e_matches` fallback branch that is unreachable in normal execution (confirmed dead by the code's own admitting comment) | Confirmed by reading the file | Safe to delete; no behavior change |
| **Low** | `paper2/espm_simple/esp_m.py` | `t_n` variable computed and never used | Confirmed by reading the file | Safe to delete |
| **Low** | `paper2/main.py` | `kw_count` is reused for both a `dict` (per-edge keyword counts) and later an `int` (`len(ilq.trees)`) — currently harmless because of execution order, but a footgun for any future edit | Confirmed by reading lines ~122, ~157 | Rename the second use to avoid the name collision |
| **Low** | `task1/task1.py: get_features_from_bbox()` | osmnx pre-2.0 positional-argument fallback (`fn(north, south, east, west, ...)`) is guarded only by parameter-name introspection on the *current* osmnx version, not by an explicit version check | Confirmed by reading the function | Pin/check `osmnx.__version__` explicitly instead of inferring compatibility from parameter names |
| **Low** | `task1/task1.py: collect_features()` bbox-expansion loop | No upper clamp on expanded bbox size (worst case ~318× the original area) or on resulting lat/lon validity | Confirmed by reading the loop and growth math (`1.75 ** 8`) | Add a sanity clamp (e.g. max bbox area, or clamp to [−90,90]/[−180,180]) |

## Logical Errors Found

- **`task2/spmbench_database_graph.py`'s README-claimed "OSM or synthetically" dual data path does not exist in that file** — it has exactly one data path (real OSM via `ox.features_from_place`). The actual synthetic generator lives in an entirely separate, unrelated file (`benchmark/benchmark.py`). This isn't a runtime bug, but it is a real logical/architectural error relative to what the file is documented to do.
- **Two unrelated synthetic-data generators exist under the single word "synthetic"** with different coordinate ranges and no shared interface: `benchmark/`'s family uses a UK-area box (lat[51,52]/lon[−0.5,0.5]), while `benchmark_osm/common.py`'s `region="synthetic"` uses a DC-area box (lat[38,39]/lon[−77,−76]). README documents only the first; `SYNC_STATUS.md` documents only the second. Neither document mentions the other exists. This risks someone assuming "the synthetic baseline" is one consistent thing across the whole repo when it is not.
- **`task2/spmbench_database_graph.py: _extract_class()`** picks the first matching tag key from a fixed priority list and silently drops any other tags present (e.g. an OSM feature tagged both `amenity=cafe` and `shop=convenience` is recorded only as `amenity=cafe`). This is a real information-loss/label-assignment design choice with no documented rationale, and it is inconsistent with `task1/task1.py`'s approach of preserving all tags in a JSON blob column.
- **Inconsistent OSM tag vocabularies between the two acquisition pipelines** — `task1/task1.py`'s `POLYGON_TAGS` includes `"natural"`; `task2/spmbench_database_graph.py`'s `REGION_TAGS` does not. Running "the same place" through both pipelines would not produce comparable feature sets, despite both claiming to extract OSM polygon/region features.
- **ESPM measured slower than MPJ/MSJ on the real UK test patterns used in this audit's verification** (3–17× slower in a quick spot check, not the full 240-pattern sweep). This doesn't indicate incorrect output (all three algorithms agreed on matches), but it does undercut the "efficiency" narrative around ESPM/IL-Quadtree that motivates implementing it at all. This may simply be a parameter-tuning issue (`split_thresh`/`lmin`/`lmax` per `get_ilq_params()`), not a defect, but it hasn't been diagnosed.

## Dead Code and Duplicates

| Item | Files | Verdict |
|---|---|---|
| `task1/task5.py` | empty file | **Delete or implement** — currently pure dead weight that misleads anyone reading the pipeline list |
| `os` / `field` imports | `paper2/espm.py` | **Delete** — confirmed unused |
| `e_counts` dict | `paper2/espm.py` | **Delete** — write-only, never read |
| `t_n` variable | `paper2/espm_simple/esp_m.py` | **Delete** — never read |
| `_compute_e_matches` else-branch | `paper2/espm.py` | **Delete** — confirmed unreachable by the code's own logic (and admitted as such in its own comment) |
| Hardcoded data tables in `make_figure.py` | `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/` | **Rewrite to read from `.md`/`.json` results** like `benchmark_osm/make_figure.py` already does — currently correct by coincidence (manually kept in sync), but will silently go stale on the next sweep re-run |
| Hardcoded scale-free edge-count table | `benchmark_mesh/query_size_sweep.py` | **Rewrite to compute live** from `benchmark_scale_free/common.py`'s builder instead of a hand-maintained `{"20": 37, ...}` dict |
| `run_timed`/`_run_timed` | duplicated in 6 files (`benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/`, `benchmark_region2/`, `benchmark_osm/common.py`, and one more variant) | **Should be deduplicated** into one shared utility — currently kept in sync by hand, which is exactly how the timeout-overrun bug above could silently diverge between copies |
| `target_matches` parameter | `task2/query.py: generate_query_graph()` | **Kept but already honestly flagged** — it's a documented no-op (`warnings.warn`), not hidden; fine to leave as-is until implemented, just don't let any result claim "controlled match planting" until it's real |
| `paper2/espm_simple/` | whole directory | **Genuinely a different (alternative) implementation, not a stale duplicate** — independently verified to produce matching results to `paper2/espm.py` on the patterns tested in this audit (not exhaustively diffed against the full 240-pattern set) |
| Hardcoded `PLACE`/`LOCATIONS` place-name strings ("Monrovia, Maryland, USA") | `task1/task1.py`, `task2/spmbench_database_graph.py` defaults, `task2/query.py: LOCATIONS` | **Should be moved to a shared config constant** — currently three independent hardcoded copies, meaning "works for any region" is unverified beyond this one town across this part of the repo |

## AI-Generated Nonsense or Suspicious Code

Nothing rises to the level of "looks generated but is actively fake" (e.g. no function fabricates results, no hardcoded "success" output disconnected from real computation, no scoring metric that doesn't measure anything). The closest candidates, and why they don't quite qualify:

- **`paper2/main.py`'s `kw_count` dict→int reuse** reads like an AI-assistant edit that bolted a second feature onto an existing variable name without checking for collision — sloppy, not malicious, currently harmless.
- **`task2/query.py`'s `target_matches` parameter** looks at first glance like a "function that claims to do something but doesn't" red flag — but on inspection it explicitly `warnings.warn`s and is honestly echoed back as unimplemented in its own metadata, which is the opposite of misleading. Not flagging as nonsense.
- **The hardcoded `make_figure.py` data tables** (see Dead Code) are the one place that *could* eventually present stale numbers as fresh results with zero indication — this is the most "looks legitimate but quietly isn't" pattern found in the repo, worth fixing before any of those three older figure scripts are relied on again.

## Invalid Assumptions

| Assumption (where stated) | Reality | Evidence |
|---|---|---|
| "synthetic" is one consistent dataset (implied by both README and SYNC_STATUS, each describing only their own version) | Two different synthetic generators exist with different coordinate boxes and no shared code | `benchmark/db_size_sweep.py` lat[51,52]/lon[−0.5,0.5] vs `benchmark_osm/common.py: _generate_synthetic_objects` lat[38,39]/lon[−77,−76] |
| "`spmbench_database_graph.py` builds database graph from OSM **or synthetically**" (README repo-structure table) | Only the OSM path exists in that file | Direct read of `task2/spmbench_database_graph.py` |
| "Connects each point to its 5 nearest neighbors" (task2.py docstring) | Actual degree can be less than k due to first-claim edge dedup | Direct read of `make_knn_edges` |
| "works for any region" (implied by general-purpose function signatures accepting a `place`/`location` parameter) | Exercised on exactly one town ("Monrovia, Maryland, USA") everywhere in the repo; no second region has ever been run through this pipeline | Hardcoded place strings in 3 separate files, no evidence of any other place ever being used |
| "this is reproducible" (seed=42 used pervasively) | True for almost everything checked, but `benchmark_scale_free/common.py` vs `benchmark_region2/common.py` use seed and seed+1 respectively for "the same" BA process, undocumented | Direct read of both `common.py` files |
| Database-shape sweep results vs. query/db-size sweep results are both described as part of one coherent "OSM benchmark" in README | True in code (both use `benchmark_osm/common.py`), but they exercise meaningfully different code paths (`run_one()` vs `run_experiment()`) with different guarantees about what's actually being varied — README does document this distinction clearly in its own "which parameter controls which graph" section, so this is a case where the README is *already correct* and just needs to be read carefully (flagging as a comprehension hazard, not a doc bug) | `README.md` "Graph shape" section, cross-checked against `common.py` |
| Maryland and Brazil results are directly comparable | Verified true — both regions' sweep scripts are parameter-identical (same `MAX_MATCHES`, timeouts, seed, query sizes) aside from the cache path and label | Direct diff of `maryland/` vs `brazil/` sweep scripts |
| "timeout" rows represent a fixed, comparable wall-clock cutoff | False — measured elapsed for timed-out runs can exceed the declared timeout by hundreds of seconds because the worker thread cannot be killed | `benchmark_mesh/results/db_size_50k.md` showing `>2251s` against a stated `1800s` cutoff |

## Tests Run

No pre-existing tests exist in the repository (confirmed: no `test_*.py`, `*_test.py`, or `tests/` directory anywhere). The following ad hoc verification commands were run during this audit (none modified the repository):

| Command/check | Result | What it proves |
|---|---|---|
| Live Overpass query via `osmnx_adapter.load_osm_objects_with_names(point=(38.9869,-76.9426), radius_m=300)` | Returned the real "Testudo (McKeldin)" statue, fountain, bicycle parking, etc. (197 raw elements, 15 objects after filtering) | OSM retrieval is live and real, not faked, re-confirmed independently of the earlier `OSM_DATA_VERIFICATION_REPORT.md` |
| Random spot-check of `osm_cache.pkl` for Maryland and Brazil | Real, geographically plausible names ("Harrington Hotel," "2201 Wilson Blvd loading dock," "Praça Fernando Costa" — mojibake'd) | Cached data is genuinely downloaded, not synthetic; also re-confirms the Brazil mojibake bug |
| `sample_objects()`/`sample_by_shape()` with requested sizes 0/1/50/1,000/10,000/200,000 against the real 69,103-object Maryland pool | Actual size matched requested size exactly in every case (clamped correctly when request > pool) | Database-size dimension works correctly, no off-by-one |
| `sample_by_shape()` across `fully_connected`/`mesh`/`scale_free` at db_size=2,000 | Measurably different top-5 keyword-pair distributions per shape | Database-shape dimension has a real, non-random effect |
| `find_findable_query()` with targets 0/5/20/100/100,000 on a 1,000-object Maryland sample, query_size=10, fully_connected | Best estimate found never exceeded 10 across all targets | Findability mechanism is real (not a placeholder) but produced a suspicious-looking flat ceiling that should be re-checked on a different db/query-size combination before trusting in a paper table |
| Constructed toy patterns (2-edge inclusion, 3-edge cycle, exclusion-flag pattern) run through MPJ, MSJ, and ESPM, plus two real UK dataset patterns (pattern 0, pattern 140) | All three algorithms agreed on identical match sets in every case | The three core algorithms are mutually consistent — the most important correctness signal in the whole audit |
| Constructed a star pattern with one deliberately unmatchable branch, run through MSJ's star-pruning | Correctly pruned the dead branch (2 candidates → 1) | Star-pruning is real, not a no-op |
| `git rev-parse --show-toplevel`, `git log`, `git rev-list --all --count`, `git check-ignore` | Repo root is `C:/Users/arjun`; local branch has 0 commits; 2 commits total in repo history; `.gitignore` does not explicitly cover `*.pkl` and the `osm_cache.pkl` files are not currently tracked by git | Confirms the critical git-hygiene finding above |
| `find . -iname requirements*.txt / pyproject.toml / environment.yml` and `find . -iname test_*.py / tests/` | Only `task1/requirements.txt` exists; zero test files anywhere | Confirms the reproducibility/testing gap |

## Recommended Next Steps

### 1. Critical fixes before Nicole reviews the code
- Fix the git situation: scope a real repository to `umdGeospatial/` (or correct the existing one's root) and commit current work — right now nothing is safely version-controlled.
- Re-download or re-decode `benchmark_osm/brazil/osm_cache.pkl` to fix the UTF-8 mojibake before trusting any Brazil result that depends on keyword/name matching.
- Decide whether `task1/task5.py` is meant to exist — either implement it or remove it from the documented pipeline so it stops looking like a silently broken step.
- Independently re-verify `find_findable_query()`'s behavior on at least one different db/query-size combination to rule out a hidden ceiling before citing findability-score results.

### 2. Important cleanup
- Deduplicate the six near-identical `run_timed` implementations into one shared utility, and either fix or clearly document the soft-timeout-overrun behavior in every results table that reports a `(timeout)` row.
- Fix `make_figure.py` in `benchmark/`, `benchmark_mesh/`, `benchmark_scale_free/` to read live `.md`/`.json` results instead of hand-transcribed tables.
- Fix the `.centroid`-vs-`representative_point()` inconsistency for `MultiLineString` geometry reduction in `task1/task3.py`, `task1/task4.py`, and `task2/spmbench_database_graph.py`.
- Clarify (in code or docs) that two different, unrelated "synthetic" datasets exist, and consider renaming one to remove the ambiguity.

### 3. Nice-to-have improvements
- Centralize the three hardcoded "Monrovia, Maryland, USA" / `LOCATIONS` copies into one shared config.
- Add explicit logging (not silent `except: pass`) around `task1/task4.py`'s QQESPM fallback and `task1/task1.py`'s initial place-query exception handler.
- Remove the small set of confirmed dead code items in `paper2/espm.py` and `paper2/espm_simple/esp_m.py`.
- Add a root-level `requirements.txt`/`pyproject.toml` covering osmnx/networkx/geopandas/shapely/matplotlib/plotnine for the whole repo, not just `task1/`.

### 4. Future testing improvements
- Add a minimal test suite (even 10-15 tests) covering: MPJ/MSJ/ESPM agreement on a few canonical patterns, `sample_objects`/`sample_by_shape` exact-size guarantees, and findability-score sanity (monotonic-ish behavior vs. target).
- Add a CI step (even just `python -m py_compile` across the repo, or a lightweight pytest run) so future edits can't silently break an algorithm's agreement with the other two without anyone noticing.
