# Information-Theoretic Source Identification in Networks

Supplementary code and numerical data for Chapters 5 and 6 of *Information-Theoretic Source Identification in Networks* by Zimeng Wang. The two studies ask different questions: which source sets can support communication at a specified rate, and whether a structural score helps rank the origin of an observed cascade.

| Study | Reproduction instructions | Thesis outputs |
|---|---|---|
| Directed capacity and source-set selection | [Chapter 5](chapter5/README.md) | Tables 5.1–5.3 and Figure 5.1 |
| Network-flow feasibility priors for singleton source identification | [Chapter 6](chapter6/README.md) | Tables 6.1–6.2 and Figure 6.2 |

Each directory is self-contained. Use a separate Python environment for each chapter, then run `python -B reproduce.py` there. The chapter READMEs also give shorter commands for regenerating tables and figures from the supplied numerical records. No manuscript or original research directory is needed.

See [Attribution and third-party notices](THIRD_PARTY_NOTICES.md) for the sources of the benchmark data and historical code.
