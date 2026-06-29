"""
db_size_50k.py  —  Region 2, Fully-Connected Query, DB size sweep
==================================================================
Q=20 fixed (fully-connected clique, 190 edges).
DB varied: 1,000 / 10,000 / 50,000 nodes.
Results -> benchmark_region2/fully_connected/results/db_size_50k.md
"""

import os, sys
from datetime import datetime, timezone

_here   = os.path.dirname(os.path.abspath(__file__))
_parent = os.path.normpath(os.path.join(_here, '..'))
sys.path.insert(0, _parent)

from common import (
    make_fully_connected_pattern, run_one, fmt_result,
    UPPER_DIST, MAX_MATCHES, TIMEOUT_S,
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX,
)

N_QUERY  = 20
DB_SIZES = [1_000, 10_000, 50_000]
OUT_DIR  = os.path.join(_here, "results")
os.makedirs(OUT_DIR, exist_ok=True)


def main():
    pattern     = make_fully_connected_pattern(N_QUERY)
    all_results = {}
    for n_db in DB_SIZES:
        res, meta = run_one(n_db, pattern, label=f"FC DB={n_db}")
        all_results[n_db] = (res, meta)

    now   = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Region 2 — Fully-Connected Query, DB Size Sweep\n",
        f"_Run date: {now}_\n",
        "**Geographic region:** Dense urban (NYC area)  "
        f"lat [{LAT_MIN}, {LAT_MAX}] x lon [{LON_MIN}, {LON_MAX}]  "
        f"(0.5 deg x 0.5 deg box)\n",
        f"**Query:** {N_QUERY} nodes, fully-connected clique, {N_QUERY*(N_QUERY-1)//2} edges\n",
        "",
        "| DB nodes | Obj/kw | MPJ matches | MPJ time | MSJ matches | MSJ time | ESPM matches | ESPM time |",
        "|----------|--------|-------------|----------|-------------|----------|--------------|-----------|",
    ]
    for n_db, (res, meta) in all_results.items():
        mpj_m, mpj_t = fmt_result(res["MPJ"])
        msj_m, msj_t = fmt_result(res["MSJ"])
        esp_m, esp_t = fmt_result(res["ESPM"])
        lines.append(
            f"| {n_db:,} | {meta['objs_kw']} | {mpj_m} | {mpj_t} "
            f"| {msj_m} | {msj_t} | {esp_m} | {esp_t} |"
        )

    out = os.path.join(OUT_DIR, "db_size_50k.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nResults -> {out}")


if __name__ == "__main__":
    main()
