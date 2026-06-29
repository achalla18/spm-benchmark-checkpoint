# Maryland OSM — Database Size Sweep (mesh)

_Run date: 2026-06-07 03:30 UTC_

Region: Maryland (DC suburbs, OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: mesh.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 1.4381 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 1.6093 |
| **1,000** | 50 | ESPM | TKDE 2020 | timeout (>120s) | >121s |
|  |  |  |  |  |  |
| **5,000** | 250 | MPJ | ICDE 2018 | timeout (>300s) | >302s |
| **5,000** | 250 | MSJ | ICDE 2018 | 10 (cap) | 14.3885 |
| **5,000** | 250 | ESPM | TKDE 2020 | timeout (>120s) | >121s |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>300s) | >300s\* |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 92.3209 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>120s) | >120s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 5,000 (s) | 10,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 1.4381 | timeout | timeout |
| MSJ | 1.6093 | 14.3885 | 92.3209 |
| ESPM | timeout | timeout | timeout |

\* The raw wall-clock measurement for this run (~10,521 s) was inflated by a host
system-sleep event during the 5-min `Thread.join` wait; the kernel-side join
timer paused while `time.perf_counter()` kept advancing. The figure/JSON have
been corrected to the true 300 s timeout boundary (confirmed by the run log:
`[MPJ] ...  TIMED OUT (>300s)`).
