# Synthetic — Database Shape Sweep

_Run date: 2026-06-10 15:51 UTC_

Region: synthetic.  DB=10,000 (shape varied).  Q=20 (shape=fully-connected, drawn from the sampled database's own top keywords).

---

## Timing results

| DB shape | n_edges (db sample) | Algorithm | Paper | Matches | Time (s) |
|----------|----------------------|-----------|-------|---------|----------|
| **fully-connected** | 190 | MPJ | ICDE 2018 | 0 | 60.7504 |
| **fully-connected** | 190 | MSJ | ICDE 2018 | 0 | 57.8188 |
| **fully-connected** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >120s |
|  |  |  |  |  |  |
| **scale-free** | 190 | MPJ | ICDE 2018 | 0 | 87.7188 |
| **scale-free** | 190 | MSJ | ICDE 2018 | 0 | 67.9814 |
| **scale-free** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |
| **mesh** | 190 | MPJ | ICDE 2018 | 0 | 87.5511 |
| **mesh** | 190 | MSJ | ICDE 2018 | 0 | 51.9709 |
| **mesh** | 190 | ESPM | TKDE 2020 | timeout (>1800s) | >121s |
|  |  |  |  |  |  |

---

## Scaling

| Algorithm | fully-connected | scale-free | mesh |
|-----------|----------|----------|----------|
| MPJ | 60.7504 | 87.7188 | 87.5511 |
| MSJ | 57.8188 | 67.9814 | 51.9709 |
| ESPM | timeout | timeout | timeout |
