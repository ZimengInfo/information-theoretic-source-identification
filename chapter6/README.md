# Chapter 6 · Network-flow feasibility priors for singleton source identification

Does adding a pairwise or collective network-flow feasibility score improve the rank of the true source of a cascade? This study compares two implementations on the same accepted trials and retains intermediate comparisons that isolate changes to the historical procedure.

## Reproduce

From `chapter6/` on Linux or WSL, use CPython 3.10.13 and the separate Chapter 6 dependencies. For example, with [uv](https://docs.astral.sh/uv/):

```sh
uv venv --python 3.10.13 .venv
. .venv/bin/activate
uv pip install -r requirements.txt
python -B reproduce.py
```

Alternatively, install `requirements.txt` with `python -m pip install -r requirements.txt` in an environment of that version. These pins reproduce the replay; they are not a recovered lockfile for the original historical experiment. The runner executes the tests, regenerates the attempt ledger and ordered trial inputs, scores all six methods, checks every trial and candidate row, and regenerates the tables and Figure 6.2. Output goes to a fresh `runs/run-*` directory (`--output PATH` selects a new directory). `--workers 1` uses one scoring process. Do not use Python's `-O` flag: it disables scientific assertions.

| To regenerate | Command | Output |
|---|---|---|
| Tables 6.1–6.2 and intermediate comparisons without resimulation | `python -B make_tables.py` | A new `runs/tables-*` directory, using the compressed score files directly |
| Figure 6.2 only | `python -B plot_figure.py` | `figures/anchor_prior_rank_gain.pdf` |
| Regression tests only | `python -B -m unittest discover -s tests` | Test results on the console |

## Methods and data

`src/historical.py` contains graph generation, independent cascade simulation, baseline scoring, anchor selection and the original reranking functions. `src/evaluation.py` regenerates the seed sequence and evaluates the following procedures. Equal scores retain graph vertex order within the candidate domain.

| Code | Procedure |
|---|---|
| H | **Historical replay:** rank all vertices using the raw baseline; add a normalized prior to the baseline top 20 only. The collective construction retains self-anchor arcs. |
| A | Remove the candidate’s own anchor arc; otherwise use H. |
| N | Normalize the baseline over all vertices; otherwise use H. |
| AN | Apply A and N together, retaining the historical top-20 pool. |
| I | Replace the prior by an anchor-membership indicator within the same pool. |
| C | **Corrected evaluation:** rank all infected candidates, exclude the candidate from its effective anchors, and separately normalize the baseline and prior on the infected set. Compute cuts on the full graph. If any effective anchor set is empty, fall back to the baseline for the entire trial. |

`config.json` gives the shared sequential seed protocol and fixed family-specific settings: collective/0.10 for BA, pairwise/0.25 for ER and collective/0.50 for WS. `data/trials/` contains the 7,516 attempted seeds, family cursors and 1,449 accepted trials, including vertex, adjacency and infected-node order, sources, anchors, baselines and candidate pools. The replay accepted 500 BA, 500 ER and 449 WS cases; WS reached the 4,000-attempt limit. **These are replay records, not recovered original trial records.**

`results/trial_metrics.csv.gz` contains one record per trial and method. `results/candidate_scores.csv.gz` contains ranks and score components for each evaluated candidate. Blank prior fields mean “not computed,” not zero. `results/tables/` contains the thesis tables (`historical_replay.csv`, `corrected_evaluation.csv`), the full six-method summaries, paired comparisons, anchor/top-20 subgroups and indicator agreement counts. `src/summaries.py` independently reconstructs trial measures from candidate scores. Rank gain is baseline rank minus final rank. The interval is the mean paired gain ± 1.96 sample standard errors, computed separately for each method and family; changes in Hit@1 and Hit@5 are percentage points.

`data/references/historical_displays.csv` retains the numbers as displayed in the saved stability table, the historical article and the earlier thesis table, including their printed precision. It supports 75 comparisons, some of repeated quantities, without requiring those documents. `selection_sweep.csv` records the saved aggregate comparison from which the family settings were selected; those settings are not retuned in the replay. `cut_examples.json` contains independent small-graph reference values used by the tests.

## Interpretation

Results are conditional on outbreaks with 6 to ⌊0.6 |V|⌋ infected vertices. H and C each use **their own baseline**; the plotted intervals are not intervals for the difference between the two methods. All three corrected mean-gain intervals include zero. This does not establish either a ranking benefit or equivalence. The three synthetic families, a single baseline and reuse of historically selected settings limit generalization. A cut-based score is not a probability of source identity or a certificate of operational multicast feasibility.
