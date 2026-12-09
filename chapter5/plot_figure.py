"""Regenerate thesis Figure 5.1 from numerical records."""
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
    rows = json.loads(path.read_bytes())
    sizes = [50,100,200]
    assert all(sum(r['n']==n and r['k']==10 for r in rows)==5 for n in sizes)
    fig, axs = plt.subplots(1,2,figsize=(6.2,2.7), layout='constrained')
    colors = ['#214b69','#a45b24']
    for ax, (suffix, ylabel, panel, scale) in zip(axs,[('calls','Capacity-oracle calls','(a)',1),('ns','Execution time (ms)','(b)',1e6)]):
        for name, label, marker, color, ls in zip(['greedy','lazy'],['Ordinary greedy','Lazy greedy'],['o','s'],colors,['-','--']):
            vals = np.array([[r[name+'_'+suffix]/scale for r in rows if r['n']==n and r['k']==10] for n in sizes])
            med = np.median(vals,axis=1)
            err = np.array([med-vals.min(axis=1),vals.max(axis=1)-med])
            ax.errorbar(sizes,med,yerr=err,fmt=marker+ls,color=color,label=label,markersize=4.5,linewidth=1.4,capsize=2.5,elinewidth=1)
        ax.set_xscale('log',base=2); ax.set_yscale('log'); ax.set_xticks(sizes); ax.xaxis.set_major_formatter(ScalarFormatter()); ax.xaxis.set_minor_formatter(NullFormatter()); ax.set_xlim(44,228)
        ax.set_ylabel(ylabel); ax.set_xlabel('Number of nodes'); ax.grid(axis='y',which='major',alpha=.22,linewidth=.6)
        ax.set_title(panel,loc='left'); ax.legend(loc='upper left',frameon=False)
    fig.savefig(destination, metadata={'CreationDate': None, 'ModDate': None}); plt.close(fig)



if __name__ == '__main__':
    (ROOT/'figures').mkdir(exist_ok=True)
    draw(ROOT/'results/greedy_pairs.json', ROOT/'figures/validated_greedy_scalability.pdf')
