"""
probe.py
========
Downloads real OSM POI data for Maryland and Brazil, caches it,
and reports data characteristics to guide benchmark design.

Run once before the actual sweeps.
"""

import os, sys, json, pickle
from collections import Counter

_here   = os.path.dirname(os.path.abspath(__file__))
_paper1 = os.path.normpath(os.path.join(_here, '..', 'paper1'))
sys.path.insert(0, _paper1)

from osmnx_adapter import load_osm_objects

REGIONS = {
    "maryland": {
        # DC suburbs: Montgomery County + parts of Prince George's County
        "bbox": (38.85, -77.20, 39.15, -76.80),
        "label": "Maryland (DC suburbs)",
    },
    "brazil": {
        # Central Sao Paulo, Brazil (~33 km x 31 km, ~1,017 km^2). Chosen as
        # the second real-data region for its very high real-world OSM POI
        # density (~92.5 obj/km^2 measured in this bbox, 94,005 objects total)
        # -- one of the most actively-mapped megacities in OSM -- which
        # comfortably supports a true 50,000-object database sample matching
        # the synthetic-data sweep's size points (1,000 / 10,000 / 50,000)
        # within a single coherent urban core.
        "bbox": (-23.70, -46.78, -23.40, -46.48),
        "label": "Sao Paulo (central), Brazil",
    },
}

TAGS = ["amenity", "shop", "tourism", "leisure", "historic",
        "healthcare", "office", "public_transport"]


def probe_region(name, cfg):
    cache_dir  = os.path.join(_here, name)
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = os.path.join(cache_dir, "osm_cache.pkl")

    if os.path.exists(cache_file):
        print(f"\n[{name}] Loading from cache: {cache_file}")
        with open(cache_file, "rb") as f:
            objects = pickle.load(f)
    else:
        print(f"\n[{name}] Downloading from Overpass API...")
        objects = load_osm_objects(bbox=cfg["bbox"], tags=TAGS)
        with open(cache_file, "wb") as f:
            pickle.dump(objects, f)
        print(f"  Cached to {cache_file}")

    # ── Stats ──────────────────────────────────────────────────────────────────
    counts = Counter()
    for obj in objects.values():
        counts.update(obj["keywords"])

    top50 = counts.most_common(50)
    lats  = [o["lat"] for o in objects.values()]
    lons  = [o["lon"] for o in objects.values()]

    print(f"\n{'='*60}")
    print(f"Region   : {cfg['label']}")
    print(f"BBox     : {cfg['bbox']}")
    print(f"Objects  : {len(objects):,}")
    print(f"Keywords : {len(counts):,} unique")
    print(f"Lat range: {min(lats):.4f} – {max(lats):.4f}")
    print(f"Lon range: {min(lons):.4f} – {max(lons):.4f}")

    # Objects per keyword coverage
    for q in [20, 40, 60]:
        top_kws  = [kw for kw, _ in counts.most_common(q)]
        covered  = sum(1 for obj in objects.values()
                       if any(kw in obj["keywords"] for kw in top_kws))
        min_freq = counts[top_kws[-1]]
        print(f"  top-{q} keywords: min freq = {min_freq:,}  |  "
              f"objects with at least one top-{q} kw: {covered:,}")

    print(f"\nTop 30 keywords:")
    for kw, cnt in top50[:30]:
        bar = "#" * min(40, cnt // max(1, len(objects) // 400))
        print(f"  {kw:<30s} {cnt:>5,}  {bar}")

    # Feasible DB sizes
    feasible = []
    for size in [500, 1_000, 2_000, 5_000, 10_000]:
        if len(objects) >= size:
            feasible.append(size)
    feasible.append(len(objects))   # always include the full set
    print(f"\nFeasible DB sizes: {feasible}")
    print(f"{'='*60}")

    return objects, counts


if __name__ == "__main__":
    results = {}
    for name, cfg in REGIONS.items():
        objects, counts = probe_region(name, cfg)
        results[name] = {"n_objects": len(objects), "n_keywords": len(counts)}

    print("\n\nSUMMARY")
    print("-" * 40)
    for name, r in results.items():
        print(f"  {name:<15} {r['n_objects']:>6,} objects  |  "
              f"{r['n_keywords']:>5,} keywords")
