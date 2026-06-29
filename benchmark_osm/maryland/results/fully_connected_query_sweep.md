# Maryland OSM — Query Size Sweep (fully-connected)

_Run date: 2026-06-06 23:47 UTC_

Region: Maryland (DC suburbs, OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: fully-connected.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 190 | MPJ | ICDE 2018 | 0 | 0.1863 |
| **20** | 190 | MSJ | ICDE 2018 | 0 | 0.2285 |
| **20** | 190 | ESPM | TKDE 2020 | 0 | 0.7253 |
|  |  |  |  |  |  |
| **40** | 780 | MPJ | ICDE 2018 | 0 | 0.1228 |
| **40** | 780 | MSJ | ICDE 2018 | 0 | 0.1529 |
| **40** | 780 | ESPM | TKDE 2020 | 0 | 0.4207 |
|  |  |  |  |  |  |
| **60** | 1770 | MPJ | ICDE 2018 | 0 | 0.1396 |
| **60** | 1770 | MSJ | ICDE 2018 | 0 | 0.2322 |
| **60** | 1770 | ESPM | TKDE 2020 | 0 | 1.0187 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 0.1863 | 0.1228 | 0.1396 | 0.66x | 1.14x |
| MSJ | 0.2285 | 0.1529 | 0.2322 | 0.67x | 1.52x |
| ESPM | 0.7253 | 0.4207 | 1.0187 | 0.58x | 2.42x |
