"""
make_db_shape_figure.py  —  database-shape sweep figures
=========================================================
Reads JSON files from results/db_shape_sweep/ produced by db_shape_sweep.py.

Generates one figure per region (3 total):
  maryland_db_shape_figure.png
  brazil_db_shape_figure.png
  synthetic_db_shape_figure.png

Each figure: single panel, x-axis = database graph shape,
y-axis = time (log scale), one line per algorithm.

Run: python benchmark_osm/make_db_shape_figure.py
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
_sweep   = os.path.join(_here, "results", "db_shape_sweep")
_results = os.path.join(_here, "results")

ALG_COLORS = {'MPJ': '#E41A1C', 'MSJ': '#377EB8', 'ESPM': '#4DAF4A'}
SHAPE_CATS = ['fully_connected', 'scale_free', 'mesh']
SHAPE_LABELS = {
    'fully_connected': 'fully-connected',
    'scale_free':      'scale-free',
    'mesh':            'mesh',
}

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


def make_db_shape_figure(region):
    path = os.path.join(_sweep, f"{region}_db_shape_sweep.json")
    payload = _load_json(path)
    if payload is None:
        print(f"  [SKIP] Missing {path}")
        return None

    data = [
        (SHAPE_LABELS.get(d['x'], d['x']), d['algo'], d['time_s'], d['timed_out'])
        for d in payload['data']
    ]
    x_cats = [SHAPE_LABELS[s] for s in SHAPE_CATS]

    img = _to_img(_panel(data, 'Database graph shape', x_cats))

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11, 5), gridspec_kw={'width_ratios': [1, 0.32]}
    )
    ax1.imshow(img); ax1.axis('off')
    ax2.axis('off')
    ax2.legend(handles=LEGEND_HANDLES, loc='center',
               frameon=True, fontsize=9,
               title='Algorithm', title_fontsize=10,
               handlelength=1.5)

    plt.tight_layout()

    out = os.path.join(_results, f"{region}_db_shape_figure.png")
    fig.savefig(out, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  Saved -> {out}")
    return out


if __name__ == '__main__':
    for region in ('maryland', 'brazil', 'synthetic'):
        print(f"[{region}]")
        make_db_shape_figure(region)
