# Brazil OSM — Query Size Sweep (scale-free)

_Run date: 2026-06-07 18:43 UTC_

Region: Sao Paulo, Brazil (OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: scale-free.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 37 | MPJ | ICDE 2018 | 0 | 0.7254 |
| **20** | 37 | MSJ | ICDE 2018 | 0 | 0.1526 |
| **20** | 37 | ESPM | TKDE 2020 | 0 | 0.8690 |
|  |  |  |  |  |  |
| **40** | 77 | MPJ | ICDE 2018 | 0 | 0.1926 |
| **40** | 77 | MSJ | ICDE 2018 | 0 | 0.2747 |
| **40** | 77 | ESPM | TKDE 2020 | 0 | 0.6604 |
|  |  |  |  |  |  |
| **60** | 117 | MPJ | ICDE 2018 | 0 | 0.3711 |
| **60** | 117 | MSJ | ICDE 2018 | 0 | 0.5326 |
| **60** | 117 | ESPM | TKDE 2020 | 0 | 0.1605 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 0.7254 | 0.1926 | 0.3711 | 0.27x | 1.93x |
| MSJ | 0.1526 | 0.2747 | 0.5326 | 1.80x | 1.94x |
| ESPM | 0.8690 | 0.6604 | 0.1605 | 0.76x | 0.24x |
