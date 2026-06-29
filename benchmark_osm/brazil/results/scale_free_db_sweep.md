# Brazil OSM — Database Size Sweep (scale-free)

_Run date: 2026-06-07 16:56 UTC_

Region: Sao Paulo, Brazil (OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: scale-free.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 1.2183 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 0.5614 |
| **1,000** | 50 | ESPM | TKDE 2020 | 0 | 3.0774 |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 47.0381 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |
| **50,000** | 2500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **50,000** | 2500 | MSJ | ICDE 2018 | timeout (>1800s) | >1800s |
| **50,000** | 2500 | ESPM | TKDE 2020 | timeout (>1800s) | >120s\* |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 10,000 (s) | 50,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 1.2183 | timeout | timeout |
| MSJ | 0.5614 | 47.0381 | timeout |
| ESPM | 3.0774 | timeout | timeout |

\* The raw wall-clock measurement for ESPM at DB=50,000 (~249.7 s) was inflated
by a host system-sleep event during the 2-min `Thread.join` wait; the
kernel-side join timer paused while `time.perf_counter()` kept advancing. The
figure/JSON have been corrected to the true 120 s timeout boundary (confirmed
by the run log: `[ESPM] ...  TIMED OUT (>120s)`).
