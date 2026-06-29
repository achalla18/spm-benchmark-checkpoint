# Brazil OSM — Query Size Sweep (fully-connected)

_Run date: 2026-06-07 18:43 UTC_

Region: Sao Paulo, Brazil (OSM POI data).  DB=1,000 (stratified sample).  Distance threshold: 0.02 deg (~2 km).  Topology: fully-connected.

---

## Timing results

| Query nodes | Edges | Algorithm | Paper | Matches | Time (s) |
|-------------|-------|-----------|-------|---------|----------|
| **20** | 190 | MPJ | ICDE 2018 | 0 | 1.1046 |
| **20** | 190 | MSJ | ICDE 2018 | 0 | 1.0420 |
| **20** | 190 | ESPM | TKDE 2020 | 0 | 2.1571 |
|  |  |  |  |  |  |
| **40** | 780 | MPJ | ICDE 2018 | 0 | 2.3387 |
| **40** | 780 | MSJ | ICDE 2018 | 0 | 2.0017 |
| **40** | 780 | ESPM | TKDE 2020 | 0 | 4.3119 |
|  |  |  |  |  |  |
| **60** | 1770 | MPJ | ICDE 2018 | 0 | 0.3030 |
| **60** | 1770 | MSJ | ICDE 2018 | 0 | 0.5805 |
| **60** | 1770 | ESPM | TKDE 2020 | 0 | 0.2592 |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | Q=20 (s) | Q=40 (s) | Q=60 (s) | 20->40 | 40->60 |
|-----------|---------|---------|---------|--------|--------|
| MPJ | 1.1046 | 2.3387 | 0.3030 | 2.12x | 0.13x |
| MSJ | 1.0420 | 2.0017 | 0.5805 | 1.92x | 0.29x |
| ESPM | 2.1571 | 4.3119 | 0.2592 | 2.00x | 0.06x |
