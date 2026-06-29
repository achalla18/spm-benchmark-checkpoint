"""
query_size_sweep.py  —  Region 2, Fully-Connected Query
=======================================================
DB=1,000 fixed.  Q varied: 20, 40, 60 nodes.
Query: fully-connected clique.
Results -> benchmark_region2/fully_connected/results/query_size_sweep.md
"""

import os, sys
from datetime import datetime, timezone

_here   = os.path.dirname(os.path.abspath(__file__))
_parent = os.path.normpath(os.path.join(_here, '..'))
sys.path.insert(0, _parent)

from common import (
    make_fully_connected_pattern, run_one, fmt_result,
    UPPER_DIST, LOWER_DIST, MAX_MATCHES, TIMEOUT_S,
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX,
)

N_DB     = 1_000
Q_SIZES  = [20, 40, 60]
OUT_DIR  = os.path.join(_here, "results")
os.makedirs(OUT_DIR, exist_ok=True)


def main():
    all_results = {}
    for q in Q_SIZES:
        pattern = make_fully_connected_pattern(q)
        res, meta = run_one(N_DB, pattern, label=f"FC Q={q}")
        all_results[q] = (res, meta)

    # ── Write results ────────────────────────────────────────────────────────
    now  = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Region 2 — Fully-Connected Query Size Sweep\n",
        f"_Run date: {now}_\n",
        "**Geographic region:** Dense urban (NYC area)  "
        f"lat [{LAT_MIN}, {LAT_MAX}] x lon [{LON_MIN}, {LON_MAX}]  "
        f"(0.5 deg x 0.5 deg box)\n",
        "**Upper distance:** 0.1 deg (~11 km) = 20% of box width "
        f"(vs 10% in Region 1)\n",
        "",
        "| Q | Edges | MPJ matches | MPJ time | MSJ matches | MSJ time | ESPM matches | ESPM time |",
        "|---|-------|-------------|----------|-------------|----------|--------------|-----------|",
    ]
    for q, (res, meta) in all_results.items():
        n_edges = meta["n_edges"]
        mpj_m, mpj_t = fmt_result(res["MPJ"])
        msj_m, msj_t = fmt_result(res["MSJ"])
        esp_m, esp_t = fmt_result(res["ESPM"])
        lines.append(f"| {q} | {n_edges} | {mpj_m} | {mpj_t} | {msj_m} | {msj_t} | {esp_m} | {esp_t} |")

    out = os.path.join(OUT_DIR, "query_size_sweep.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nResults -> {out}")


if __name__ == "__main__":
    main()
