# Maryland OSM — Query Size Sweep (mesh)

_Run date: 2026-06-06 23:50 UTC_

Region: Maryland (DC suburbs, OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: mesh.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 40 | MPJ | ICDE 2018 | 0 | 0.1012 |
| **20** | 40 | MSJ | ICDE 2018 | 0 | 0.0917 |
| **20** | 40 | ESPM | TKDE 2020 | timeout (>120s) | >120s |
|  |  |  |  |  |  |
| **40** | 80 | MPJ | ICDE 2018 | 0 | 0.4521 |
| **40** | 80 | MSJ | ICDE 2018 | 0 | 0.4341 |
| **40** | 80 | ESPM | TKDE 2020 | 0 | 0.7162 |
|  |  |  |  |  |  |
| **60** | 120 | MPJ | ICDE 2018 | 0 | 0.7918 |
| **60** | 120 | MSJ | ICDE 2018 | 0 | 1.0830 |
| **60** | 120 | ESPM | TKDE 2020 | 0 | 1.4172 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 0.1012 | 0.4521 | 0.7918 | 4.47x | 1.75x |
| MSJ | 0.0917 | 0.4341 | 1.0830 | 4.73x | 2.49x |
| ESPM | timeout | 0.7162 | 1.4172 | N/A | 1.98x |
