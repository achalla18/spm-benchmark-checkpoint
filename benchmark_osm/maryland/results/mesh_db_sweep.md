# Maryland OSM — Database Size Sweep (mesh)

_Run date: 2026-06-07 21:48 UTC_

Region: Maryland (DC suburbs, OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: mesh.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 3.0365 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 3.6577 |
| **1,000** | 50 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>1800s) | >301s |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 557.9460 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |
| **50,000** | 2500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **50,000** | 2500 | MSJ | ICDE 2018 | timeout (>1800s) | >1801s |
| **50,000** | 2500 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 10,000 (s) | 50,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 3.0365 | timeout | timeout |
| MSJ | 3.6577 | 557.9460 | timeout |
| ESPM | timeout | timeout | timeout |
