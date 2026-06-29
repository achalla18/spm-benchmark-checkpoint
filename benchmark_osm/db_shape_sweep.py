"""
db_shape_sweep.py  —  database-shape sweep (all regions)
==========================================================
The existing query_size_sweep.py / db_size_sweep.py scripts vary the QUERY
graph's topology (mesh / scale-free / fully-connected); the database sample
itself has no predetermined graph structure.

This script instead holds the query fixed (Q=20, fully-connected) and DB
size fixed (10,000), and varies the *database* shape via run_experiment()'s
db_shape parameter (sample_by_shape() in common.py) -- i.e. which objects
get sampled into the database is stratified by the db_shape's keyword-pair
edges.

Run across all three regions: maryland, brazil (Sao Paulo), synthetic.

Results -> benchmark_osm/results/db_shape_sweep/<region>_db_shape_sweep.md/.json
"""

import os, sys, json
from datetime import datetime, timezone

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _here)

from common import run_experiment, REGIONS, SHAPES, TIMEOUT_S, MAX_MATCHES

DB_SIZE     = 10_000
QUERY_SIZE  = 20
QUERY_SHAPE = "fully_connected"

_results_dir = os.path.join(_here, "results", "db_shape_sweep")
os.makedirs(_results_dir, exist_ok=True)


def write_results(region, all_results):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def _fmt(r):
        if r["timed_out"]:
            return f"timeout (>{TIMEOUT_S}s)", f">{r['time_s']:.0f}s"
        cap = " (cap)" if r["matches"] >= MAX_MATCHES else ""
        return f"{r['matches']}{cap}", f"{r['time_s']:.4f}"

    lines = [
        f"# {region.title()} — Database Shape Sweep\n",
        f"_Run date: {now}_\n",
        f"Region: {region}.  DB={DB_SIZE:,} (shape varied).  "
        f"Q={QUERY_SIZE} (shape={QUERY_SHAPE.replace('_', '-')}, drawn from the "
        f"sampled database's own top keywords).\n",
        "---", "",
        "## Timing results", "",
        "| DB shape | query edges | Algorithm | Paper | Matches | Time (s) |",
        "|----------|-------------|-----------|-------|---------|----------|",
    ]
    for shape in SHAPES:
        res, meta = all_results[shape]
        for algo, r in res.items():
            m_str, t_str = _fmt(r)
            lines.append(
                f"| **{shape.replace('_', '-')}** | {meta['n_edges']} | {algo} "
                f"| {r['paper']} | {m_str} | {t_str} |"
            )
        lines.append("|  |  |  |  |  |  |")

    shape_hdrs = " | ".join(s.replace("_", "-") for s in SHAPES)
    lines += ["", "---", "", "## Scaling", "",
              f"| Algorithm | {shape_hdrs} |",
              "|-----------|" + "|".join(["-" * 10] * len(SHAPES)) + "|"]
    for algo in ["MPJ", "MSJ", "ESPM"]:
        cells = []
        for shape in SHAPES:
            r = all_results[shape][0][algo]
            cells.append("timeout" if r["timed_out"] else f"{r['time_s']:.4f}")
        lines.append(f"| {algo} | {' | '.join(cells)} |")

    md_path = os.path.join(_results_dir, f"{region}_db_shape_sweep.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    json_data = []
    for shape in SHAPES:
        res, meta = all_results[shape]
        for algo, r in res.items():
            json_data.append({
                "x": shape,
                "algo": algo,
                "time_s": r["time_s"],
                "timed_out": r["timed_out"],
            })
    json_path = os.path.join(_results_dir, f"{region}_db_shape_sweep.json")
    with open(json_path, "w") as f:
        json.dump({"region": region, "sweep": "db_shape",
                   "db_size": DB_SIZE, "n_query": QUERY_SIZE,
                   "query_shape": QUERY_SHAPE, "data": json_data}, f, indent=2)

    return md_path


if __name__ == "__main__":
    for region in REGIONS:
        print(f"\n{'='*68}")
        print(f"REGION: {region.upper()}")
        print(f"{'='*68}")

        all_results = {}
        for db_shape in SHAPES:
            print(f"\n  -- db_shape={db_shape} --")
            res, meta = run_experiment(
                region, DB_SIZE, db_shape, QUERY_SIZE, QUERY_SHAPE,
            )
            all_results[db_shape] = (res, meta)

        out = write_results(region, all_results)
        print(f"\nResults -> {out}")

        print(f"\n{'Shape':>16}  {'Algorithm':<8} {'Matches':>9}  {'Time':>12}")
        print("-" * 52)
        for db_shape in SHAPES:
            res, _ = all_results[db_shape]
            for algo, r in res.items():
                m = "timeout" if r["timed_out"] else str(r["matches"])
                t = f">{TIMEOUT_S}s" if r["timed_out"] else f"{r['time_s']:.4f}s"
                print(f"{db_shape:>16}  {algo:<8} {m:>9}  {t:>12}")
            print()
