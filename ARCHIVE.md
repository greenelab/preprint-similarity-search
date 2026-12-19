# Maintaining the archive

## Sources

The example is Lee et al., [bioRxiv 10.1101/2020.05.03.066597](https://doi.org/10.1101/2020.05.03.066597).
Paper and journal ranks are transcribed from the screenshots in
[Figure 4](https://doi.org/10.1371/journal.pbio.3001470.g004) of Nicholson
et al., PLOS Biology (2022), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The original [figure file](https://github.com/greenelab/annorxiver_manuscript/blob/7558071ad2da76adbf1938f361135ef9a90b04f4/content/images/Figure_4.png)
is stored unchanged. The demo adapts the layout, abbreviates the author lists and
adds links to the published articles. Its controls, timing and narration are new.

The May 11, 2021 plot contains 2,358,312 papers in 511 occupied squares.
The matching square at (1.28, −5.52) has 3,711 papers and the same five
leading journal counts as panel E. The red marker is **centered in that
square**. The exact continuous model coordinates are not part of the replay.
The map keeps density, top journals and the first of the original 50 PCs.
It omits the remaining PCs, term lists and remote word clouds. PC1 scores
are rounded to five decimals. The logo comes from `frontend/src/logo.svg`.

## Reproduce the map

Use the pinned historical file. The later plot on the default branch has
different counts. This example uses the Python standard library and checks
the SHA-256 of the input before generating the compact data.

```sh
git fetch origin e7082c44e51c26f9282f6071b89b9e92526a9465
git show e7082c44e51c26f9282f6071b89b9e92526a9465:frontend/public/data/plot.json > /tmp/pss-may-2021.json
python3 tools/build_map.py /tmp/pss-may-2021.json
python3 tools/check_archive.py
git diff --exit-code -- docs/landscape.js
```

## GitHub Pages handoff

1. Before cutover, record the published `gh-pages` revision, the service
   revision, local patches, dependencies, model and matching map. Preserve a
   verified private copy of `journals.tsv`, `kd_tree.pkl`, `pmc_map.pkl`,
   `word_model.wv.pkl`, the index version, `embeddings_full.tsv` and the
   corresponding spaCy model. Keep the checksum manifest separate from the
   copy. Test restoration in isolation and review redistribution rights
   before considering a public data release. Exclude submitted text, caches,
   credentials, request logs and user records.
2. Review and stop installed updater jobs on the API and updater hosts
   before changing their repository checkout. The historical scripts can
   pull, restart processes and push to the default branch. Check cloud
   schedules and deployment access separately. Removing the repository's
   React publisher and API monitor cannot stop host jobs.
3. Test the archive locally as described in the README. Confirm there are
   no requests to the old API, then check replay, pause, reduced motion,
   the map, a bookmarked URL with a DOI query string, links and narrow
   layouts. A saved DOI query string is ignored.
4. After approval and merge, set **Settings → Pages → Deploy from a branch**
   to **master → /docs**. Keep the previous branch for rollback. Confirm
   HTTPS, the existing project URL, the site assets and the setup page.
   To roll back while the service is still available, restore the previous
   Pages source.
5. Coordinate API retirement, provider arrangements, certificates, DNS,
   cloud resources and credentials separately. Verify the archive before
   shutting down compute or removing any storage. The earlier hardening
   proposal was for a live deployment. Do not merge its publishing or
   monitoring workflows into the archived site.
