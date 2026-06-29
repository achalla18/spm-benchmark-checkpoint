"""
make_figure.py  —  Scale-free query benchmark figure (Barabasi-Albert m=2)
Output: results/scale_free_figure.png

Both panels are identical size (no legend inside).
Shared legend placed to the right by matplotlib.
"""

import io, os
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import matplotlib.lines as mlines
import pandas as pd
from plotnine import (
    ggplot, aes, geom_line, geom_point,
    scale_y_log10, scale_color_manual, scale_shape_manual,
    labs, theme_bw, theme,
    element_text, element_rect, element_blank, element_line,
)

_here    = os.path.dirname(os.path.abspath(__file__))
_results = os.path.normpath(os.path.join(_here, '..', 'results'))

TIMEOUT_S  = 1800
ALG_COLORS = {'MPJ': '#E41A1C', 'MSJ': '#377EB8', 'ESPM': '#4DAF4A'}

# ── Data (source: benchmark_scale_free/results/query_size_sweep.md, db_size_50k.md) ──

QUERY_DATA = [
    # Q=20: 37 BA edges
    ('20', 'MPJ',   0.3002,  False),
    ('20', 'MSJ',   0.1630,  False),
    ('20', 'ESPM',  1.6412,  False),
    # Q=40: 77 BA edges
    ('40', 'MPJ',   0.1283,  False),
    ('40', 'MSJ',   0.1897,  False),
    ('40', 'ESPM',  1.3318,  False),
    # Q=60: 117 BA edges
    ('60', 'MPJ',   0.5184,  False),
    ('60', 'MSJ',   0.8569,  False),
    ('60', 'ESPM',  1.4453,  False),
]

DB_DATA = [
    ('1,000',  'MPJ',  0.2510,     False),
    ('1,000',  'MSJ',  0.1473,     False),
    ('1,000',  'ESPM', 1.9380,     False),
    ('10,000', 'MPJ',  TIMEOUT_S,  True),
    ('10,000', 'MSJ',  10.1940,    False),
    ('10,000', 'ESPM', TIMEOUT_S,  True),
    ('50,000', 'MPJ',  TIMEOUT_S,  True),
    ('50,000', 'MSJ',  4058.5805,  False),
    ('50,000', 'ESPM', TIMEOUT_S,  True),
]

COLS = ['x_label', 'algorithm', 'time_s', 'timed_out']

# ── Panel builder ─────────────────────────────────────────────────────────────

def _panel(data, xlabel, x_cats):
    df = pd.DataFrame(data, columns=COLS)
    df['x_label'] = pd.Categorical(df['x_label'], categories=x_cats, ordered=True)
    return (
        ggplot(df, aes('x_label', 'time_s', color='algorithm', group='algorithm'))
        + geom_line(size=1.1)
        + geom_point(aes(shape='timed_out'), size=4, stroke=0.7)
        + scale_y_log10(
            name='Time (seconds)',
            breaks=[0.1, 1, 10, 100, 1000],
            labels=['0.1', '1', '10', '100', '1000'],
        )
        + scale_color_manual(name='Algorithm', values=ALG_COLORS)
        + scale_shape_manual(
            name='',
            values={False: 'o', True: 'v'},
            labels={False: 'completed', True: 'timed out  (> 30 min)'},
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


# ── Render panels ─────────────────────────────────────────────────────────────

img1 = _to_img(_panel(QUERY_DATA, 'Number of query nodes',    ['20', '40', '60']))
img2 = _to_img(_panel(DB_DATA,    'Number of database nodes', ['1,000', '10,000', '50,000']))

# ── Stitch + shared legend ────────────────────────────────────────────────────

legend_handles = [
    mlines.Line2D([0], [0], color='#E41A1C', marker='o', markersize=8,
                  linewidth=1.5, label='MPJ'),
    mlines.Line2D([0], [0], color='#377EB8', marker='o', markersize=8,
                  linewidth=1.5, label='MSJ'),
    mlines.Line2D([0], [0], color='#4DAF4A', marker='o', markersize=8,
                  linewidth=1.5, label='ESPM'),
    mlines.Line2D([], [], color='none', label=''),   # spacer
    mlines.Line2D([0], [0], color='gray', marker='o', markersize=8,
                  linewidth=0, label='completed'),
    mlines.Line2D([0], [0], color='gray', marker='v', markersize=8,
                  linewidth=0, label='timed out (> 30 min)'),
]

fig, (ax1, ax2, ax3) = plt.subplots(
    1, 3, figsize=(16, 5), gridspec_kw={'width_ratios': [1, 1, 0.32]}
)
ax1.imshow(img1); ax1.axis('off')
ax2.imshow(img2); ax2.axis('off')
ax3.axis('off')
ax3.legend(handles=legend_handles, loc='center',
           frameon=True, fontsize=9,
           title='Algorithm', title_fontsize=10,
           handlelength=1.5)

plt.tight_layout()

out = os.path.join(_results, 'scale_free_figure.png')
fig.savefig(out, dpi=150, bbox_inches='tight')
print(f'Saved -> {out}')
plt.close()
