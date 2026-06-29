# Brazil — Database Shape Sweep

_Run date: 2026-06-10 15:37 UTC_

Region: brazil.  DB=10,000 (shape varied).  Q=20 (shape=fully-connected, drawn from the sampled database's own top keywords).

---

## Timing results

| DB shape | n_edges (db sample) | Algorithm | Paper | Matches | Time (s) |
|----------|----------------------|-----------|-------|---------|----------|
| **fully-connected** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **fully-connected** | 190 | MSJ | ICDE 2018 | 10 (cap) | 295.2504 |
| **fully-connected** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **scale-free** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **scale-free** | 190 | MSJ | ICDE 2018 | 10 (cap) | 339.4157 |
| **scale-free** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |
| **mesh** | 190 | MPJ | ICDE 2018 | timeout (>1800s) | >300s |
| **mesh** | 190 | MSJ | ICDE 2018 | 10 (cap) | 841.9236 |
| **mesh** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | fully-connected | scale-free | mesh |
|-----------|----------|----------|----------|
| MPJ | timeout | timeout | timeout |
| MSJ | 295.2504 | 339.4157 | 841.9236 |
| ESPM | timeout | timeout | timeout |
