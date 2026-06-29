# Maryland OSM — Database Size Sweep (scale-free)

_Run date: 2026-06-07 00:21 UTC_

Region: Maryland (DC suburbs, OSM POI data).  Q=20 (top-20 keywords).  Distance threshold: 0.02 deg (~2 km).  Topology: scale-free.

---

## Timing results

| DB nodes | Obj/kw | Algorithm | Paper | Matches | Time (s) |
|----------|--------|-----------|-------|---------|----------|
| **1,000** | 50 | MPJ | ICDE 2018 | 0 | 0.7974 |
| **1,000** | 50 | MSJ | ICDE 2018 | 0 | 0.6745 |
| **1,000** | 50 | ESPM | TKDE 2020 | 0 | 1.6087 |
|  |  |  |  |  |  |
| **5,000** | 250 | MPJ | ICDE 2018 | timeout (>300s) | >300s |
| **5,000** | 250 | MSJ | ICDE 2018 | 10 (cap) | 7.8452 |
| **5,000** | 250 | ESPM | TKDE 2020 | timeout (>120s) | >120s |
|  |  |  |  |  |  |
| **10,000** | 500 | MPJ | ICDE 2018 | timeout (>300s) | >300s |
| **10,000** | 500 | MSJ | ICDE 2018 | 10 (cap) | 44.5142 |
| **10,000** | 500 | ESPM | TKDE 2020 | timeout (>120s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | 1,000 (s) | 5,000 (s) | 10,000 (s) |
|-----------|----------|----------|----------|
| MPJ | 0.7974 | timeout | timeout |
| MSJ | 0.6745 | 7.8452 | 44.5142 |
| ESPM | 1.6087 | timeout | timeout |
