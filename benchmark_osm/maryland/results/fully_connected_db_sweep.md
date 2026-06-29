# Maryland OSM — Database Size Sweep (fully-connected)

_Run date: 2026-06-07 20:00 UTC_

Region: Maryland (DC suburbs, OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: fully-connected.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 0.4758 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 0.4690 |
| **1,000** | 50 | ESPM | TKDE 2020 | 0 | 1.6550 |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 114.6999 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **50,000** | 2500 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **50,000** | 2500 | MSJ | ICDE 2018 | timeout (>1800s) | >1800s |
| **50,000** | 2500 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 10,000 (s) | 50,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 0.4758 | timeout | timeout |
| MSJ | 0.4690 | 114.6999 | timeout |
| ESPM | 1.6550 | timeout | timeout |
