"""
query_size_sweep.py  —  Maryland OSM, query size sweep
=======================================================
DB=1,000 fixed (stratified sample of real OSM POIs).
Query size varied: 20, 40, 60 nodes.
All three query topologies: fully-connected, scale-free, mesh.

Results -> benchmark_osm/maryland/results/<topology>_query_sweep.md
"""

import os, sys, json
from datetime import datetime, timezone

_here   = os.path.dirname(os.path.abspath(__file__))
_osm    = os.path.normpath(os.path.join(_here, '..'))
sys.path.insert(0, _osm)

from common import (
    load_cache, get_top_keywords, sample_objects, run_one,
    TIMEOUT_S, MAX_MATCHES, UPPER_DEG, MESH_K, BA_M,
    make_fc_pattern, make_sf_pattern, make_mesh_pattern,
)

REGION      = "maryland"
N_DATABASE  = 1_000
QUERY_SIZES = [20, 40, 60]
TOPOLOGIES  = ["fully_connected", "scale_free", "mesh"]

_results_dir = os.path.join(_here, "results")
os.makedirs(_results_dir, exist_ok=True)


def write_results(topology, all_results):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def _fmt(r):
        if r["timed_out"]:
            return f"timeout (>{TIMEOUT_S}s)", f">{r['time_s']:.0f}s"
        cap = " (cap)" if r["matches"] >= MAX_MATCHES else ""
        return f"{r['matches']}{cap}", f"{r['time_s']:.4f}"

    topo_label = topology.replace("_", "-")
    lines = [
        f"# Maryland OSM — Query Size Sweep ({topo_label})\n",
        f"_Run date: {now}_\n",
        f"Region: Maryland (DC suburbs, OSM POI data).  "
        f"DB=1,000 (stratified sample).  "
        f"Distance threshold: {UPPER_DEG} deg (~2 km).  "
        f"Topology: {topo_label}.\n",
        "---", "",
        "## Timing results", "",
        "| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |",
        "|-------------|-------|-----------|-------|---------|----------|",
    ]
    for n_q in QUERY_SIZES:
        res, meta = all_results[n_q]
        for algo, r in res.items():
            m_str, t_str = _fmt(r)
            lines.append(
                f"| **{n_q}** | {meta['n_edges']} | {algo} "
                f"| {r['paper']} | {m_str} | {t_str} |"
            )
        lines.append("|  |  |  |  |  |  |")

    lines += ["", "---", "", "## Scaling", "",
              "| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |",
              "|-----------|---------|---------|---------|--------|--------|"]
    for algo in ["MPJ", "MSJ", "ESPM"]:
        times = [(all_results[q][0][algo]["time_s"],
                  all_results[q][0][algo]["timed_out"]) for q in QUERY_SIZES]
        def _c(t, to): return "timeout" if to else f"{t:.4f}"
        def _f(i, j):
            t1, to1 = times[i]; t2, to2 = times[j]
            return "N/A" if (to1 or to2) else f"{t2/t1:.2f}x"
        t1,to1=times[0]; t2,to2=times[1]; t3,to3=times[2]
        lines.append(
            f"| {algo} | {_c(t1,to1)} | {_c(t2,to2)} | {_c(t3,to3)} "
            f"| {_f(0,1)} | {_f(1,2)} |"
        )

    md_path = os.path.join(_results_dir, f"{topology}_query_sweep.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # JSON for figure script
    json_data = []
    for n_q in QUERY_SIZES:
        res, _ = all_results[n_q]
        for algo, r in res.items():
            json_data.append({
                "x": str(n_q),
                "algo": algo,
                "time_s": r["time_s"],
                "timed_out": r["timed_out"],
            })
    json_path = os.path.join(_results_dir, f"{topology}_query_sweep.json")
    with open(json_path, "w") as f:
        json.dump({"region": REGION, "topology": topology, "sweep": "query",
                   "db_size": N_DATABASE, "data": json_data}, f, indent=2)

    return md_path


if __name__ == "__main__":
    print(f"Loading Maryland OSM cache...")
    all_objects = load_cache(REGION)
    print(f"  {len(all_objects):,} objects loaded")

    for topology in TOPOLOGIES:
        print(f"\n{'='*68}")
        print(f"TOPOLOGY: {topology.upper()}")
        print(f"{'='*68}")

        all_results = {}
        for n_q in QUERY_SIZES:
            top_kws = get_top_keywords(all_objects, n_q)
            sample  = sample_objects(all_objects, top_kws, N_DATABASE)
            res, meta = run_one(sample, top_kws, topology)
            all_results[n_q] = (res, meta)

        out = write_results(topology, all_results)
        print(f"\nResults -> {out}")

        print(f"\n{'Q':>4}  {'edges':>6}  {'Algorithm':<8} {'Matches':>9}  {'Time':>12}")
        print("-" * 48)
        for n_q in QUERY_SIZES:
            res, meta = all_results[n_q]
            for algo, r in res.items():
                m = "timeout" if r["timed_out"] else str(r["matches"])
                t = f">{TIMEOUT_S}s" if r["timed_out"] else f"{r['time_s']:.4f}s"
                print(f"{n_q:>4}  {meta['n_edges']:>6}  {algo:<8} {m:>9}  {t:>12}")
            print()
