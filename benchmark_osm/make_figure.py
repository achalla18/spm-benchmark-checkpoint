"""
make_figure.py  —  OSM benchmark figures
=========================================
Reads JSON result files produced by query_size_sweep.py and db_size_sweep.py.

Generates one two-panel figure per region x topology (6 total):
  Left  : query size sweep (x = Q nodes, DB=1,000 fixed)
  Right : DB size sweep    (x = DB nodes, Q=20 fixed)

Output: benchmark_osm/results/
  maryland_fully_connected_figure.png
  maryland_scale_free_figure.png
  maryland_mesh_figure.png
  brazil_fully_connected_figure.png
  brazil_scale_free_figure.png
  brazil_mesh_figure.png
"""

import io, os, json
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import matplotlib.lines as mlines
from plotnine import (
    ggplot, aes, geom_line, geom_point,
    scale_y_log10, scale_color_manual, scale_shape_manual,
    labs, theme_bw, theme,
    element_text, element_rect, element_blank, element_line,
)

_here    = os.path.dirname(os.path.abspath(__file__))
_results = os.path.join(_here, "results")
os.makedirs(_results, exist_ok=True)

TIMEOUT_S  = 1800
ALG_COLORS = {'MPJ': '#E41A1C', 'MSJ': '#377EB8', 'ESPM': '#4DAF4A'}

LEGEND_HANDLES = [
    mlines.Line2D([0], [0], color='#E41A1C', marker='o', markersize=8,
                  linewidth=1.5, label='MPJ'),
    mlines.Line2D([0], [0], color='#377EB8', marker='o', markersize=8,
                  linewidth=1.5, label='MSJ'),
    mlines.Line2D([0], [0], color='#4DAF4A', marker='o', markersize=8,
                  linewidth=1.5, label='ESPM'),
    mlines.Line2D([], [], color='none', label=''),
    mlines.Line2D([0], [0], color='gray', marker='o', markersize=8,
                  linewidth=0, label='completed'),
    mlines.Line2D([0], [0], color='gray', marker='v', markersize=8,
                  linewidth=0, label='timed out (algorithm-specific limit)'),
]

REGION_DIRS = {
    "maryland": os.path.join(_here, "maryland", "results"),
    "brazil":   os.path.join(_here, "brazil",   "results"),
}

QUERY_CATS = ['20', '40', '60']

DB_CATS = {
    "maryland": ['1,000', '10,000', '50,000'],
    "brazil":   ['1,000', '10,000', '50,000'],
}


def _load_json(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def _panel(data, xlabel, x_cats):
    df = pd.DataFrame(data, columns=['x_label', 'algorithm', 'time_s', 'timed_out'])
    df['x_label'] = pd.Categorical(df['x_label'], categories=x_cats, ordered=True)
    return (
        ggplot(df, aes('x_label', 'time_s', color='algorithm', group='algorithm'))
        + geom_line(size=1.1)
        + geom_point(aes(shape='timed_out'), size=4, stroke=0.7)
        + scale_y_log10(
            name='Time (seconds)',
            breaks=[0.01, 0.1, 1, 10, 100, 1000],
            labels=['0.01', '0.1', '1', '10', '100', '1000'],
        )
        + scale_color_manual(name='Algorithm', values=ALG_COLORS)
        + scale_shape_manual(
            name='',
            values={False: 'o', True: 'v'},
            labels={False: 'completed', True: 'timed out (algorithm-specific limit)'},
        )
        + labs(x=xlabel)
        + theme_bw()
        + theme(
            figure_size=(7, 5),
            axis_title_x=element_text(size=10, margin={'t': 8}),
            axis_title_y=element_text(size=11, margin={'r': 8}),
            axis_text_x=element_text(size=9),
            axis_text_y=element_text(size=9),
            legend_position='none',
            panel_grid_minor=element_blank(),
            panel_grid_major=element_line(color='#dddddd'),
            panel_background=element_rect(fill='white'),
        )
    )


def _to_img(plot):
    buf = io.BytesIO()
    plot.save(buf, format='png', dpi=150, verbose=False)
    buf.seek(0)
    return mpimg.imread(buf)


def _json_to_tuples(payload):
    """Convert JSON data list -> list of (x_label, algo, time_s, timed_out)."""
    return [(d['x'], d['algo'], d['time_s'], d['timed_out']) for d in payload['data']]


def make_figure(region, topology):
    res_dir = REGION_DIRS[region]
    q_path  = os.path.join(res_dir, f"{topology}_query_sweep.json")
    db_path = os.path.join(res_dir, f"{topology}_db_sweep.json")

    q_json  = _load_json(q_path)
    db_json = _load_json(db_path)

    if q_json is None:
        print(f"  [SKIP] Missing {q_path}")
        return
    if db_json is None:
        print(f"  [SKIP] Missing {db_path}")
        return

    q_data  = _json_to_tuples(q_json)
    db_data = _json_to_tuples(db_json)
    db_cats = DB_CATS[region]

    img1 = _to_img(_panel(q_data,  'Number of query nodes',    QUERY_CATS))
    img2 = _to_img(_panel(db_data, 'Number of database nodes', db_cats))

    fig, (ax1, ax2, ax3) = plt.subplots(
        1, 3, figsize=(16, 5), gridspec_kw={'width_ratios': [1, 1, 0.32]}
    )
    ax1.imshow(img1); ax1.axis('off')
    ax2.imshow(img2); ax2.axis('off')
    ax3.axis('off')
    ax3.legend(handles=LEGEND_HANDLES, loc='center',
               frameon=True, fontsize=9,
               title='Algorithm', title_fontsize=10,
               handlelength=1.5)

    plt.tight_layout()

    out = os.path.join(_results, f"{region}_{topology}_figure.png")
    fig.savefig(out, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  Saved -> {out}")
    return out


if __name__ == '__main__':
    regions    = ["maryland", "brazil"]
    topologies = ["fully_connected", "scale_free", "mesh"]

    saved = []
    for region in regions:
        for topology in topologies:
            print(f"[{region} / {topology}]")
            path = make_figure(region, topology)
            if path:
                saved.append(path)

    print(f"\nDone. {len(saved)} figure(s) written to {_results}")
