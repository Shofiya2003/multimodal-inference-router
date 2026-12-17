"""Figures for the report's Evaluation section (Section 6).

Usage (baseline rr/least/ect/adaptive runs live on the phase2-experiments branch):
  git show origin/phase2-experiments:results/routing/requests.csv > /tmp/p2-requests.csv
  python analysis/evaluation/eval_figures.py /tmp/p2-requests.csv

Writes into analysis/evaluation/figures/:
  eval_cdf.svg       TTFT / TPOT / E2E CDFs, Poisson 100% seed 1, six policies   (6.3)
  eval_modality.svg  met-all-SLOs by modality, Poisson 100% seed 1 and Bursty 70% (6.3)
  eval_split.svg     split node pairs and copy time as a share of TTFT             (6.6)
  eval_sweep.svg     seven-policy load sweep on the multi-turn trace               (6.8)
"""
import csv
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'figures'
OUT.mkdir(exist_ok=True)
NEW = ROOT / 'results/routing-split/live-amx/requests.csv'
SPLITS = ROOT / 'results/routing-split/live-amx/splits.csv'
SWEEP = ROOT / 'results/7-policies/routing/summary_dialogue.csv'
OLD = Path(sys.argv[1])
PNG = '--png' in sys.argv   # also write PNG previews


def save(fig, name):
    fig.savefig(OUT / f'{name}.svg')
    if PNG:
        fig.savefig(OUT / f'{name}.png', dpi=200, facecolor='white')


# Fixed colour per policy across every figure (categorical slots of the reference palette).
COLOR = {'stage-split': '#257de0', 'stage': '#f47230', 'ect': '#00b894', 'least': '#f2a600',
         'adaptive': '#ee7fac', 'rr': '#8c8c8c', 'stage-tpot': '#008a17',
         'stage-prefix': '#6a4ce2', 'stage-both': '#ec4647'}
NAME = {'rr': 'RR', 'least': 'Least', 'ect': 'ECT', 'adaptive': 'Adaptive', 'stage': 'Stage',
        'stage-split': 'STRIDE', 'stage-tpot': 'Stage-TPOT', 'stage-prefix': 'Stage-Prefix',
        'stage-both': 'Stage-Both'}
OURS = {'stage', 'stage-split', 'stage-tpot', 'stage-prefix', 'stage-both'}
INK, INK2, GRID = '#1f1f1f', '#5c5c5c', '#e3e3e3'

plt.rcParams.update({
    'font.size': 7.5, 'axes.titlesize': 8, 'axes.labelsize': 7.5, 'legend.fontsize': 7,
    'xtick.labelsize': 7, 'ytick.labelsize': 7, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
    'xtick.color': INK2, 'ytick.color': INK2, 'text.color': INK, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6,
    'axes.axisbelow': True, 'svg.fonttype': 'path', 'legend.frameon': False,
})


def truthy(v):
    return str(v).strip().lower() in ('true', '1', '1.0')


def load_runs():
    """(policy, trace) -> list of runs (each a list of request rows), main runs only, in run order."""
    runs = defaultdict(list)
    for r in csv.DictReader(open(NEW)):
        if r['cluster'] in ('aws-p2-amx', 'aws-p2-amx-rep', 'aws-p2-amx-s2'):
            runs[r['run_id']].append(r)
    for r in csv.DictReader(open(OLD)):
        if r['cluster'] == 'aws-p2-amx' or (r['cluster'] == 'aws-p2' and r['policy'] == 'adaptive'):
            runs[r['run_id']].append(r)
    points = defaultdict(list)
    for rid in sorted(runs):
        rows = runs[rid]
        points[(rows[0]['policy'], rows[0]['trace'])].append(rows)
    return points


def style(policy):
    return dict(color=COLOR[policy], lw=1.6 if policy in OURS else 1.2,
                ls='-' if policy in OURS else (0, (4, 2)), label=NAME[policy])


def ecdf(ax, xs, policy):
    xs = np.sort(np.asarray(xs, float))
    ys = np.arange(1, len(xs) + 1) / len(xs)
    ax.step(xs, ys, where='post', **style(policy))


def fig_cdf(points):
    trace = 'poisson-load1.0-s1'
    pols = ['rr', 'least', 'adaptive', 'ect', 'stage', 'stage-split']
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 1.8), constrained_layout=True)
    panels = [('ttft_s', 'TTFT (s)', 1.0), ('tpot_ms', 'TPOT (ms)', 1.0), ('e2e_s', 'End-to-end latency (s)', 1.0)]
    for ax, (key, label, _) in zip(axes, panels):
        for p in pols:
            rows = points[(p, trace)][0]          # first run of each point, as in the latency table
            xs = [float(r[key]) for r in rows if r['status'] == 'ok' and r[key] not in ('', None)]
            xs = [x for x in xs if x > 0]
            ecdf(ax, xs, p)
        ax.set_xscale('log')
        ax.set_xlabel(label)
        ax.set_ylim(0, 1.01)
        ax.set_yticks([0, .25, .5, .75, 1])
    axes[0].set_ylabel('Fraction of requests')
    axes[0].set_xlim(0.1, 1000)
    axes[1].set_xlim(40, 2000)
    axes[2].set_xlim(1, 1000)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='outside upper center', ncol=6, handlelength=2.2, columnspacing=1.4)
    save(fig, 'eval_cdf')
    plt.close(fig)


def fig_modality(points):
    traces = [('poisson-load1.0-s1', '(a) Poisson 100%, seed 1'), ('onoff-load0.7-s1', '(b) Bursty 70%, seed 1')]
    pols = ['least', 'ect', 'stage', 'stage-split']
    mods = ['chat', 'text', 'image', 'audio']
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.1), sharey=True, constrained_layout=True)
    w = 0.2
    for ax, (trace, title) in zip(axes, traces):
        for i, p in enumerate(pols):
            vals = []
            for m in mods:
                per_run = []
                for rows in points[(p, trace)]:
                    sel = [r for r in rows if r['modality'] == m]
                    per_run.append(100 * sum(truthy(r['overall_slo_met']) for r in sel) / len(sel))
                vals.append(st.mean(per_run))
            x = np.arange(len(mods)) + (i - 1.5) * w
            ax.bar(x, vals, w * 0.9, color=COLOR[p], label=NAME[p], edgecolor='white', linewidth=0.6)
        ax.set_xticks(np.arange(len(mods)), [m.capitalize() for m in mods])
        ax.set_title(title, loc='left')
        ax.set_ylim(0, 100)
        ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('Met all SLOs (%)')
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='outside upper center', ncol=4)
    save(fig, 'eval_modality')
    plt.close(fig)


def fig_split():
    keep = ('aws-p2-amx', 'aws-p2-amx-rep', 'aws-p2-amx-s2')
    rows = [r for r in csv.DictReader(open(SPLITS))
            if r['cluster'] in keep and r['policy'] == 'stage-split' and r['status'] == 'ok']
    short = lambda n: n.split('.')[0]
    pairs = Counter()
    kind = {}
    for r in rows:
        k = f"{short(r['src'])} → {short(r['dst'])}"
        pairs[k] += 1
        kind[k] = ('back' if r['dst'] == r['src'] else
                   'planned' if r['dst'] == r['planned_dst'] else 'other')
    # A pair can mix 'planned' and 'other'; colour by whether decode left the prompt node.
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.2), constrained_layout=True,
                               gridspec_kw={'width_ratios': [1.1, 1]})
    items = pairs.most_common()[::-1]
    labels = [k for k, _ in items]
    vals = [v for _, v in items]
    cols = ['#b5b5b5' if kind[k] == 'back' else COLOR['stage-split'] for k in labels]
    a.barh(labels, vals, color=cols, height=0.7)
    for y, v in enumerate(vals):
        a.text(v + 2, y, str(v), va='center', fontsize=6.5, color=INK2)
    a.set_xlabel('Split requests (prompt node → decode node)')
    a.set_title(f'(a) Node pairs, {len(rows)} splits in 6 runs', loc='left')
    a.grid(axis='y', visible=False)
    a.set_xlim(0, max(vals) * 1.15)
    from matplotlib.patches import Patch
    a.legend(handles=[Patch(color=COLOR['stage-split'], label='decoded on another node'),
                      Patch(color='#b5b5b5', label='decoded back on prompt node (copy unused)')],
             loc='lower right', fontsize=6.5)

    share = [100 * float(r['copy_s']) / float(r['dst_ttft_s']) for r in rows
             if r['dst_ttft_s'] and float(r['dst_ttft_s']) > 0]
    xs = np.sort(share)
    b.step(xs, np.arange(1, len(xs) + 1) / len(xs), where='post', color=COLOR['stage-split'], lw=1.6)
    p50, p95 = np.percentile(share, 50), np.percentile(share, 95)
    for q, v in (('median', p50), ('p95', p95)):
        b.axvline(v, color=INK2, lw=0.8, ls=(0, (2, 2)))
        b.text(v + 0.6, 0.06 if q == 'median' else 0.3, f'{q} {v:.1f}%', fontsize=6.5, color=INK2)
    b.set_xlim(0, 30)
    b.set_ylim(0, 1.01)
    b.set_xlabel('KV copy time as a share of the request\'s TTFT (%)')
    b.set_ylabel('Fraction of splits')
    b.set_title('(b) Copy cost', loc='left')
    save(fig, 'eval_split')
    plt.close(fig)


def fig_sweep():
    rows = [r for r in csv.DictReader(open(SWEEP)) if r['group'] == 'all']
    pols = ['least', 'ect', 'stage', 'stage-split', 'stage-tpot', 'stage-prefix', 'stage-both']
    loads = [('mixed-load0.6-s1', 60), ('mixed-load1.0-s1', 100), ('mixed-load1.4-s1', 140)]
    keys = [('overall_slo_attainment', '(a) Met all SLOs'), ('ttft_slo_attainment', '(b) TTFT met'),
            ('tpot_slo_attainment', '(c) TPOT met')]
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.2), sharey=True, constrained_layout=True)
    for ax, (key, title) in zip(axes, keys):
        for p in pols:
            ys = [100 * float(next(r for r in rows if r['trace'] == t and r['policy'] == p)[key]) for t, _ in loads]
            ax.plot([l for _, l in loads], ys, marker='o', ms=3.5, mec='white', mew=0.6, **style(p))
        ax.set_xticks([60, 100, 140], ['60%', '100%', '140%'])
        ax.set_xlabel('Nominal load')
        ax.set_title(title, loc='left')
        ax.set_ylim(0, 100)
    axes[0].set_ylabel('Requests (%)')
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc='outside upper center', ncol=7, handlelength=2.2, columnspacing=1.2)
    save(fig, 'eval_sweep')
    plt.close(fig)


if __name__ == '__main__':
    pts = load_runs()
    fig_cdf(pts)
    fig_modality(pts)
    fig_split()
    fig_sweep()
    print('wrote', *sorted(p.name for p in OUT.glob('*.svg')))
