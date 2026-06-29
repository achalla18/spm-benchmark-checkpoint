# Maryland OSM — Query Size Sweep (scale-free)

_Run date: 2026-06-06 23:47 UTC_

Region: Maryland (DC suburbs, OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: scale-free.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 37 | MPJ | ICDE 2018 | 0 | 0.0930 |
| **20** | 37 | MSJ | ICDE 2018 | 0 | 0.0948 |
| **20** | 37 | ESPM | TKDE 2020 | 0 | 0.2313 |
|  |  |  |  |  |  |
| **40** | 77 | MPJ | ICDE 2018 | 0 | 0.0759 |
| **40** | 77 | MSJ | ICDE 2018 | 0 | 0.1137 |
| **40** | 77 | ESPM | TKDE 2020 | 0 | 0.2150 |
|  |  |  |  |  |  |
| **60** | 117 | MPJ | ICDE 2018 | 0 | 0.1802 |
| **60** | 117 | MSJ | ICDE 2018 | 0 | 0.3078 |
| **60** | 117 | ESPM | TKDE 2020 | 0 | 0.3606 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 0.0930 | 0.0759 | 0.1802 | 0.82x | 2.37x |
| MSJ | 0.0948 | 0.1137 | 0.3078 | 1.20x | 2.71x |
| ESPM | 0.2313 | 0.2150 | 0.3606 | 0.93x | 1.68x |
