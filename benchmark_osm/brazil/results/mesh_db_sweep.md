# Brazil OSM — Database Size Sweep (mesh)

_Run date: 2026-06-07 17:53 UTC_

Region: Sao Paulo, Brazil (OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: mesh.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 2.4299 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 1.9476 |
| **1,000** | 50 | ESPM | TKDE 2020 | 0 | 2.4275 |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s\* |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 122.0673 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |
| **50,000** | 2500 | MPJ | ICDE 2018 | timeout (>1800s) | >301s |
| **50,000** | 2500 | MSJ | ICDE 2018 | timeout (>1800s) | >1801s |
| **50,000** | 2500 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 10,000 (s) | 50,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 2.4299 | timeout | timeout |
| MSJ | 1.9476 | 122.0673 | timeout |
| ESPM | 2.4275 | timeout | timeout |

\* The raw wall-clock measurement for MPJ at DB=10,000 (~578.7 s) was inflated
by a host system-sleep event during the 5-min `Thread.join` wait; the
kernel-side join timer paused while `time.perf_counter()` kept advancing. The
figure/JSON have been corrected to the true 300 s timeout boundary (confirmed
by the run log: `[MPJ] ...  TIMED OUT (>300s)`).
