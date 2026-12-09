# Chapter 5 · Source-set selection and computational efficiency

This study evaluates backward elimination, ordinary forward greedy search and lazy greedy search on directed graphs. Two capacity calculations are kept distinct. For unicast, both the sources and the receivers may cooperate. For independent-source multicast, each receiver must recover every source message. The latter calculation uses a cut-constrained rate-allocation linear program, not the pooled-receiver max-flow calculation.

## Reproduce

On Linux or WSL, create a CPython 3.11.15 environment. For example, from `chapter5/` with [uv](https://docs.astral.sh/uv/):

```sh
uv venv --python 3.11.15 .venv
. .venv/bin/activate
uv pip install -r requirements.txt
python -B reproduce.py
```

With an existing environment of that version, `python -m pip install -r requirements.txt` is equivalent. `requirements.txt` pins the tested packages, including NetworkX and SciPy. The runner executes the regression suite, regenerates the graphs, evaluates all methods, checks every non-timing record against the reference, and writes to a new `runs/run-*` directory. It does not overwrite the archived results. To choose a **new** directory, pass `--output PATH`.

| To regenerate | Command | Output |
|---|---|---|
| Tables 5.1–5.3 only | `python -B make_tables.py` | Three CSVs in a new `runs/tables-*` directory |
| Figure 5.1 only | `python -B plot_figure.py` | `figures/validated_greedy_scalability.pdf` |
| Regression tests only | `python -B -m unittest discover -s tests` | Test results on the console |

## Inputs and records

- `config.json` defines the graph families, budgets, rates, seeds and timing protocol. `inputs/graphs.json` retains all vertices, directed weighted edges and receiver sets, including disconnected graphs. `inputs/entropy_butterfly.json` is the relabeled analytical fixture; see the [upstream notice](../THIRD_PARTY_NOTICES.md).
- `src/oracles.py` contains directed max-flow, exhaustive outgoing-cut enumeration, the independent-source LP and the source-cooperation comparison. `src/algorithms.py` implements the three selection algorithms. `src/study.py` evaluates feasible proper subsets, minimum cardinality, and exact optima over all sets of size **at most** the budget. Ties and deletion scans use ascending node index.
- `results/analytical.json`, `subset_oracles.json`, `domain_checks.json`, `backward.json` and `greedy_pairs.json` record the individual results. `results/tables/` contains the reported backward-elimination, forward-greedy and scaling tables. `greedy_pairs.json` includes the **archived** nanosecond measurements used in Table 5.3 and Figure 5.1; the figure shows medians and ranges over five graphs per size, not confidence intervals.
- Each fresh run keeps its own times in `results/greedy_pairs.json` and `tables_new_timings/` **inside that run**. Its `thesis_tables/` and Figure 5.1 use the archived times. `results/timings/` records one separate Linux replication; it is not an input to any thesis figure.

## Interpretation

The small benchmark has 15 unit-capacity graphs (BA, ER, WS, seeds 100–104); each has ten vertices and eight eligible nonreceivers. The two highest-indexed vertices are receivers, and edges point from lower to higher index. Unicast flow and exhaustive directed cuts are compared on all subsets. The larger BA comparison uses 50, 100 and 200 vertices at budget ten, with no exhaustive optimization at those sizes. Independent-source multicast is checked on small analytical examples only. A zero optimum has no defined approximation ratio.

A feasible set returned by backward elimination is inclusionwise minimal, not necessarily smallest. Exact greedy agreement on this finite grid is not a claim of exact optimization on other graphs. Timings depend on the system and measure search with fresh oracles, not graph generation or output. This is the directed benchmark reported in the revised thesis, not a reconstruction of earlier exploratory synthetic trials or a test of causal source identification.
