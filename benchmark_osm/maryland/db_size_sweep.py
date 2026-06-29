"""
db_size_sweep.py  —  Maryland OSM, database size sweep
=======================================================
Q=20 fixed (top-20 OSM keywords as node labels).
DB size varied: 1,000 / 10,000 / 50,000 -- matches the synthetic-data and
Brazil sweeps' size points exactly (cache holds 69,103 objects, comfortably
supporting a true 50,000-object stratified sample).
All three query topologies: fully-connected, scale-free, mesh.

Results -> benchmark_osm/maryland/results/<topology>_db_sweep.md
"""

import os, sys, json
from datetime import datetime, timezone

_here   = os.path.dirname(os.path.abspath(__file__))
_osm    = os.path.normpath(os.path.join(_here, '..'))
sys.path.insert(0, _osm)

from common import (
    load_cache, get_top_keywords, sample_objects, run_one,
    TIMEOUT_S, MAX_MATCHES, UPPER_DEG,
)

REGION     = "maryland"
N_QUERY    = 20
TOPOLOGIES = ["fully_connected", "scale_free", "mesh"]

_results_dir = os.path.join(_here, "results")
os.makedirs(_results_dir, exist_ok=True)


def write_results(topology, all_results, db_sizes):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    topo_label = topology.replace("_", "-")

    def _fmt(r):
        if r["timed_out"]:
            return f"timeout (>{TIMEOUT_S}s)", f">{r['time_s']:.0f}s"
        cap = " (cap)" if r["matches"] >= MAX_MATCHES else ""
        return f"{r['matches']}{cap}", f"{r['time_s']:.4f}"

    lines = [
        f"# Maryland OSM — Database Size Sweep ({topo_label})\n",
        f"_Run date: {now}_\n",
        f"Region: Maryland (DC suburbs, OSM POI data).  "
        f"Q={N_QUERY} (top-{N_QUERY} keywords).  "
        f"Distance threshold: {UPPER_DEG} deg (~2 km).  "
        f"Topology: {topo_label}.\n",
        "---", "",
        "## Timing results", "",
        "| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |",
        "|----------|--------|-----------|-------|---------|----------|",
    ]
    for n_db in db_sizes:
        res, meta = all_results[n_db]
        for algo, r in res.items():
            m_str, t_str = _fmt(r)
            lines.append(
                f"| **{n_db:,}** | {meta['objs_kw']} | {algo} "
                f"| {r['paper']} | {m_str} | {t_str} |"
            )
        lines.append("|  |  |  |  |  |  |")

    db_hdrs = " | ".join(f"{n:,} (s)" for n in db_sizes)
    lines += ["", "---", "", "## Scaling", "",
              f"| Algorithm | {db_hdrs} |",
              "|-----------|" + "|".join(["-"*10]*len(db_sizes)) + "|"]
    for algo in ["MPJ", "MSJ", "ESPM"]:
        times = [(all_results[n][0][algo]["time_s"],
                  all_results[n][0][algo]["timed_out"]) for n in db_sizes]
        def _c(t, to): return "timeout" if to else f"{t:.4f}"
        cells = " | ".join(_c(t, to) for t, to in times)
        lines.append(f"| {algo} | {cells} |")

    md_path = os.path.join(_results_dir, f"{topology}_db_sweep.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # JSON for figure script
    json_data = []
    for n_db in db_sizes:
        res, _ = all_results[n_db]
        for algo, r in res.items():
            json_data.append({
                "x": f"{n_db:,}",
                "algo": algo,
                "time_s": r["time_s"],
                "timed_out": r["timed_out"],
            })
    json_path = os.path.join(_results_dir, f"{topology}_db_sweep.json")
    with open(json_path, "w") as f:
        json.dump({"region": REGION, "topology": topology, "sweep": "db",
                   "n_query": N_QUERY, "data": json_data}, f, indent=2)

    return md_path


if __name__ == "__main__":
    print(f"Loading Maryland OSM cache...")
    all_objects = load_cache(REGION)
    n_full = len(all_objects)
    # 1K / 10K / 50K — matches the synthetic-data and Brazil sweeps exactly
    db_sizes = [1_000, 10_000, 50_000]
    print(f"  {n_full:,} objects loaded  |  DB sizes: {db_sizes}")

    top_kws = get_top_keywords(all_objects, N_QUERY)
    print(f"  Top-{N_QUERY} keywords: {top_kws}")

    for topology in TOPOLOGIES:
        print(f"\n{'='*68}")
        print(f"TOPOLOGY: {topology.upper()}")
        print(f"{'='*68}")

        all_results = {}
        for n_db in db_sizes:
            sample = sample_objects(all_objects, top_kws, n_db)
            res, meta = run_one(sample, top_kws, topology)
            all_results[n_db] = (res, meta)

        out = write_results(topology, all_results, db_sizes)
        print(f"\nResults -> {out}")

        print(f"\n{'DB':>8}  {'Algorithm':<8} {'Matches':>9}  {'Time':>12}")
        print("-" * 44)
        for n_db in db_sizes:
            res, _ = all_results[n_db]
            for algo, r in res.items():
                m = "timeout" if r["timed_out"] else str(r["matches"])
                t = f">{TIMEOUT_S}s" if r["timed_out"] else f"{r['time_s']:.4f}s"
                print(f"{n_db:>8,}  {algo:<8} {m:>9}  {t:>12}")
            print()
