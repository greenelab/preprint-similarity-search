# Staging, release and rollback

## Before merge

1. Record the live API, updater and Pages commits, any local changes, Python
   environments, language model, checkpoints, corpus version and plot. Preserve
   a matched rollback copy and rehearse the restore in an isolated environment.
2. Disable the old automatic pull, publish and VM startup jobs **on the hosts**
   before merging. Changing repository cron templates cannot change installed
   jobs. Remove repository write credentials from the serving host. Provision
   OS patching separately. Merging still publishes the web client to Pages.
3. Prepare a separate candidate installation. Keep the current service on its
   approved data until the checks below pass. Never mix old and new model files.
   Use synthetic or public samples for review. Never replay submitted text.

## Prepare a baseline without waiting for new PMC articles

Use a reviewed checkout and Python 3.12 on Linux. From the checkout root run
`bash server/deployment/setup.bash` once in a new release directory. This
creates a venv and runs the offline tests. Activate it and change into server.
Prepare a new empty candidate directory outside the checkout.

- Use the original trusted word-vector build to export an **already loaded**
  word model. In that offline environment use
  `artifacts.export_words(model, destination)`. It writes words.json and
  words.npy. Verify the vocabulary order, shape and a sample of row values
  against the source. If only an unverified serialized model remains, recover
  the trusted training output first. No pickle loader runs in the service.
- From the approved embeddings_full.tsv, call
  `artifacts.export_papers(filename, destination)`. Copy the corresponding
  journals.tsv and plot.json from that same release. The encoder is included
  in the reviewed checkout. Its one-time regeneration tool checks the original
  TensorFlow graph against NumPy using 128 synthetic vectors. Run it only with
  the reviewed repository checkpoint in a separate maintainer environment.
- Set `PSS_DATA_DIR` to the candidate directory, then run
  `python tests.py /path/to/embeddings_full.tsv`. Compare more than these two
  self-matches before approving a release. Generate a manifest using
  `python release.py manifest "$PSS_DATA_DIR" > /path/to/candidate.sha256`.
  Record its provenance and digest separately from data storage. A checksum
  supplied by the same untrusted source cannot authenticate a release.

## Verify and serve

Install reviewed files under each immutable release directory, using
server/data for the six data files. Place the independently approved manifest
at server/SHA256SUMS. Use a dedicated unprivileged pss account with read-only
access to code, venv, manifest and data. Run
`python release.py verify data SHA256SUMS` and
`gunicorn --check-config --preload wsgi:app` from server. The production
entry point verifies data before listening. Keep each release intact while
its workers are running. Use the supplied single-threaded synchronous worker
configuration for spaCy memory zones. Never enable Flask debug mode.

- Compare representative public DOI, arXiv, XML, PDF and synthetic plain-text
  searches with the approved baseline. Review top-ten IDs, ties, distances,
  coordinates and the plot. The NLP model changed. Exact blockwise Euclidean
  search reads the full paper matrix on each uncached request. Measure cold
  and warm latency, peak memory, disk throughput, startup verification time
  and concurrency on production-sized data before approving it.
- Test Nginx configuration, TLS, host validation, no-store responses, limits,
  proxy timeouts, CORS and error logs. Tune the proposed per-IP limit for
  institutional NAT traffic. Only one browser origin is configured, defaulting
  to https://greenelab.github.io. Use PSS_CLIENT_ORIGIN in isolated staging.
  CORS does not authenticate public callers. The text endpoint accepts UTF-8
  text/plain up to 1,000,000 bytes. Configure upstream logging and monitoring
  to exclude bodies, query strings and document identifiers. Ensure temporary
  storage and any core dumps are protected. The client looks up matching
  public IDs with NCBI. Avoid sensitive inputs.
- Use separate staging hosts for cutover checks. Provision the TLS certificate
  and the pss account first. Install the proxy and Supervisor templates under
  deployment only after review. Point /srv/pss/current at the approved
  release, restart just the search service and verify it before shifting
  traffic. Coordinate the matching plot through a separately reviewed Pages
  change where needed. Confirm scheduled monitoring is enabled and failures
  reach the on-call team. The scheduled job no longer files public issues.

## Future updates

[NCBI retired the legacy bulk distribution](https://pmc.ncbi.nlm.nih.gov/about/new-in-pmc/).
Keep the old timer disabled. Validate the replacement PMC Cloud Service feed,
licenses, record counts, XML naming, journal directories and checksums before
resuming refreshes. This PR accepts reviewed local archives in the historical
layout. It does not implement a new cloud importer.

On a separate Linux build host with R and ggplot2, run
`bash auto-updater/deployment/setup.bash`. In auto-updater activate .venv.
Provision the previous output under data/last_run/output with embeddings_full,
global_token_counts, pmc_oa_file_list and pmc_tsne_square TSVs. Place
pca_components.tsv, words.json and words.npy in data/static. Set
PSS_PMC_ARCHIVES to an absolute read-only directory containing verified
*.xml.tar.gz archives with journal/PMC-ID.xml entries. Run `bash run.bash`.
It writes a new candidate directory, checks self-matches and produces a
manifest. Review the inputs, counts, plot and manifest before promotion.
Advance last_run only after approval. Retain rollback data and remove obsolete
candidates under the team's retention policy.

## Rollback

Stop promotion on a mismatch, excessive latency or unexpected data handling.
Route traffic back to the previous healthy instance or restore the previous
release path, its service configuration, data and environment together and
restart the search service. Restore the matching Pages artifact and verify a
known public example. Leave automatic pulls disabled during recovery.
