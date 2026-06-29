# Maryland — Database Shape Sweep

_Run date: 2026-06-10 14:49 UTC_

Region: maryland.  DB=10,000 (shape varied).  Q=20 (shape=fully-connected, drawn from the sampled database's own top keywords).

---

## Timing results

| DB shape | n_edges (db sample) | Algorithm | Paper | Matches | Time (s) |
|----------|----------------------|-----------|-------|---------|----------|
| **fully-connected** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **fully-connected** | 190 | MSJ | ICDE 2018 | 10 (cap) | 107.8759 |
| **fully-connected** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **scale-free** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **scale-free** | 190 | MSJ | ICDE 2018 | 0 | 251.2791 |
| **scale-free** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **mesh** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >649s |
| **mesh** | 190 | MSJ | ICDE 2018 | 0 | 107.8493 |
| **mesh** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | fully-connected | scale-free | mesh |
|-----------|----------|----------|----------|
| MPJ | timeout | timeout | timeout |
| MSJ | 107.8759 | 251.2791 | 107.8493 |
| ESPM | timeout | timeout | timeout |
