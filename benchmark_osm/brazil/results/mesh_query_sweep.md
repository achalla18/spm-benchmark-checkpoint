# Brazil OSM — Query Size Sweep (mesh)

_Run date: 2026-06-07 18:43 UTC_

Region: Sao Paulo, Brazil (OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: mesh.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 40 | MPJ | ICDE 2018 | 0 | 0.3391 |
| **20** | 40 | MSJ | ICDE 2018 | 0 | 0.1694 |
| **20** | 40 | ESPM | TKDE 2020 | 0 | 0.5943 |
|  |  |  |  |  |  |
| **40** | 80 | MPJ | ICDE 2018 | 0 | 0.2892 |
| **40** | 80 | MSJ | ICDE 2018 | 0 | 0.3057 |
| **40** | 80 | ESPM | TKDE 2020 | 0 | 0.4755 |
|  |  |  |  |  |  |
| **60** | 120 | MPJ | ICDE 2018 | 0 | 0.4004 |
| **60** | 120 | MSJ | ICDE 2018 | 0 | 0.7093 |
| **60** | 120 | ESPM | TKDE 2020 | 0 | 0.2437 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 0.3391 | 0.2892 | 0.4004 | 0.85x | 1.38x |
| MSJ | 0.1694 | 0.3057 | 0.7093 | 1.80x | 2.32x |
| ESPM | 0.5943 | 0.4755 | 0.2437 | 0.80x | 0.51x |
