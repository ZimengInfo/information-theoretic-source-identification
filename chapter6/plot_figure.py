"""Regenerate thesis Figure 6.2 from numerical records."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter, NullFormatter

ROOT = Path(__file__).resolve().parent


def draw(path, destination):
    plt.rcParams.update({'font.family': 'serif', 'font.serif': ['DejaVu Serif'],
                         'font.size': 10, 'axes.labelsize': 10, 'axes.titlesize': 10,
                         'legend.fontsize': 9, 'xtick.labelsize': 9, 'ytick.labelsize': 9,
                         'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.linewidth': .8, 'savefig.bbox': 'tight', 'savefig.pad_inches': .06})
    with path.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    colors = ['#214b69','#a45b24']
    fig, ax=plt.subplots(figsize=(5.9,2.65),layout='constrained')
    ys=np.array([2,1,0])
    for arm,label,delta,marker,color in [('H','Historical replay',.14,'o',colors[0]),('C','Corrected evaluation',-.14,'s',colors[1])]:
        items=[next(r for r in rows if r['family']==f and r['arm']==arm) for f in ['BA','ER','WS']]
        center=np.array([float(r['rank_gain']) for r in items]); low=np.array([float(r['ci_low']) for r in items]); high=np.array([float(r['ci_high']) for r in items]);
        ax.errorbar(center,ys+delta,xerr=[center-low,high-center],fmt=marker,color=color,label=label,markersize=5,elinewidth=1.3,capsize=3,linestyle='none')
    ax.axvline(0,color='#555555',ls='--',lw=1)
    ax.set_yticks(ys,['BA (500)','ER (500)','WS (449)']); ax.set_ylim(-.6,2.6); ax.set_xlim(-.16,.63)
    ax.set_xlabel('Mean true-source rank gain'); ax.grid(axis='x',alpha=.18,linewidth=.6)
    ax.legend(loc='upper center',bbox_to_anchor=(.5,1.16),ncol=2,frameon=False)
    fig.savefig(destination, metadata={'CreationDate': None, 'ModDate': None}); plt.close(fig)


if __name__ == '__main__':
    (ROOT/'figures').mkdir(exist_ok=True)
    draw(ROOT/'results/tables/arm_summary.csv', ROOT/'figures/anchor_prior_rank_gain.pdf')
