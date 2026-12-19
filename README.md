# Preprint Similarity Search

[Interactive archive](https://greenelab.github.io/preprint-similarity-search/) ·
[Paper in PLOS Biology](https://doi.org/10.1371/journal.pbio.3001470) ·
[AnnoRxiver research code](https://github.com/greenelab/annorxiver)

We retired the public search service. Preprint Similarity Search used the text of
a bioRxiv or medRxiv preprint to find similar papers, suggest journals and
place the preprint on a map of PubMed Central.

The archive replays one published search. It includes the six papers and ten
journals shown in [Figure 4](https://doi.org/10.1371/journal.pbio.3001470.g004)
and a browsable 511-square map. The example uses only local files. It does
not accept new submissions, contact a search service or load analytics.

## Run locally

Open [docs/index.html](docs/index.html) in a local checkout or serve
the folder from the repository root with Python 3.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Visit <http://127.0.0.1:8000/> and select **Play example**. Choose Papers,
Journals or Map to inspect a result directly. Select a square or use the
arrow keys to explore the map. Home returns to the example preprint. Switch
between paper density and the first principal component (PC1).

To restore the historical application, follow the
[setup guide](https://greenelab.github.io/preprint-similarity-search/run.html)
or open [docs/run.html](docs/run.html) locally. Full search needs a trusted
matching data snapshot and a legacy scientific environment. The four runtime
data files are outside Git. The original service code and updater remain
available for reference. The historical host scripts assume production
cloud resources and should not be used for local setup.

See [ARCHIVE.md](ARCHIVE.md) for data provenance, verification and the
GitHub Pages handoff.
