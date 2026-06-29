# Maryland OSM — Database Size Sweep (fully-connected)

_Run date: 2026-06-07 00:06 UTC_

Region: Maryland (DC suburbs, OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: fully-connected.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 0.2381 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 0.2664 |
| **1,000** | 50 | ESPM | TKDE 2020 | 0 | 0.8056 |
|  |  |  |  |  |  |
| **5,000** | 250 | MPJ | ICDE 2018 | timeout (>300s) | >300s |
| **5,000** | 250 | MSJ | ICDE 2018 | 10 (cap) | 12.7026 |
| **5,000** | 250 | ESPM | TKDE 2020 | timeout (>120s) | >120s |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>300s) | >300s |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 87.1873 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>120s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 5,000 (s) | 10,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 0.2381 | timeout | timeout |
| MSJ | 0.2664 | 12.7026 | 87.1873 |
| ESPM | 0.8056 | timeout | timeout |
