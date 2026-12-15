# Hardening the installed service

Keep the existing server, outbound address, search index, word vectors, model,
map and API paths. This is a manual update to a working installation. The
scripts no longer provision hosts or refresh the corpus.

## Before merging

* On the API host, disable the installed `launch-updater-vm.bash` and
  `update-data.bash` jobs. On the updater, disable `pkg-upgrade.bash` and
  `run.bash`. Check timers and cloud schedules too. Verify the updater is
  idle. Changing the cron templates cannot remove existing jobs. An old
  script can pull master or overwrite live files before it sees this change.
* Preserve the previous checkout, environment, configuration, data snapshot,
  frontend plot and published site. Record the deployed Python and package
  versions, English model version, submodule revision and local patches.
  Schedule OS patching separately. Keep the legacy updater offline until its
  data source and publication workflow have been reviewed.
* A push to master publishes the client to GitHub Pages. Stage the candidate
  API and client together first. Compare the plot to the installed snapshot.
  Confirm the deployed client origin, including any custom domain. The API
  defaults to `https://greenelab.github.io`. Set `PSS_CLIENT_ORIGIN` to the
  exact origin without a trailing slash if needed.
* Review remaining dependency advisories against the candidate environment.
  Python 3.8 is [past upstream support](https://devguide.python.org/versions/).
  Older TensorFlow, spaCy, scikit-learn and their dependencies constrain
  updates, including Flask and Werkzeug. Passing these tests cannot establish
  that this environment is fully patched. Record a risk decision before
  exposing a candidate. Keep framework and index migrations separate.

## Stage a copy without customer traffic

1. Check out the reviewed commit in isolation. Use the pinned SAUCIE submodule
   and reproduce the existing TensorFlow 2 compatibility edit in its
   `utils.py` (replace `import tensorflow as tf` with the two lines below).
   The Linux workflow exercises the same edit against the stored checkpoint.

   ```python
   import tensorflow.compat.v1 as tf
   tf.disable_eager_execution()
   ```

2. Prepare a **separate** environment using the installed scientific versions
   and the same `en_core_web_sm` package. Compare with `server/requirements.txt`
   before installing `server/requirements-web.txt`. Stop on unexpected changes
   to the numerical, language or model packages. The Linux job tests a Python
   3.8 reference build and uses older build tools for smart-open. Prefer a
   verified environment copy or approved wheels on the host. Run `pip check`,
   audit the final inventory, and remove unused telemetry integrations.
3. Copy the four known-good files into the candidate's `server/data/`.
   [Pickles must come from a trusted source](https://scikit-learn.org/stable/model_persistence.html#security-maintainability-limitations).
   Independently approve and protect the checksum file. Generate it in the
   trusted source directory in this order, never from an unverified candidate.

   ```bash
   sha256sum journals.tsv kd_tree.pkl pmc_map.pkl word_model.wv.pkl > /protected/SHA256SUMS
   ```

4. Use a dedicated worker identity without sudo, repository keys, cloud
   credentials or write access to the checkout, environment, model and data.
   Restrict access to VM metadata and unnecessary outbound services. Grant
   only the directory traversal and read access needed under the installed
   paths. Adapt `user=pss` and paths in the Supervisor template to the host.
   Run the following as that identity on an isolated copy with sufficient
   memory for one full model. This preflight reads the four checksums before
   importing the app and runs a synthetic search without provider requests.

   ```bash
   cd server
   export PSS_PYTHON=/path/to/candidate/venv/bin/python
   bash deployment/setup.bash /protected/SHA256SUMS
   "$PSS_PYTHON" ./tests.py /path/to/matching/embeddings_full.tsv
   ```

   The second command checks the first and last indexed papers when the
   matching embeddings are available. Compare paper and journal rankings,
   distances and coordinates against the previous version for fixed public
   examples and synthetic text. CI uses a small generated index.
5. Exercise the candidate through a loopback Gunicorn port and staged nginx
   configuration. Keep one synchronous single-threaded worker for SIGALRM.
   Check memory, initial load, recycling and timeouts. Confirm `nginx -t`,
   certificate renewal, the exact browser origin and the built client.
   Test a public DOI through the existing approved provider egress, including
   the PDF path. Check arXiv, the map and metadata. Use only synthetic text
   for `POST /text` (UTF-8 plain text, at most 1,000,000 bytes). Verify an
   oversized body fails and request contents stay out of logs and tracing.
   The app no longer caches raw submissions. Older NLP code can retain
   vocabulary in process memory until worker recycling.

## Cutover and rollback

After approval, switch code and environment together, keeping the same
read-only data. Validate the installed nginx configuration before reloading.
Reread Supervisor configuration and update only `gunicorn-app`. Verify the
running revision, repeat the public and synthetic searches and check resource
use. A greeting at `/` alone is insufficient. Confirm the published UI and
the new **Monitor public search** workflow on master. Check a manual run,
failure notifications and the next scheduled run. [Inactive public repositories
can lose scheduled runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).
The monitor uses only a public DOI and has no issue-writing permissions.

If checks regress, restore the previous checkout, environment, configuration
and matching data together. Restart only the affected service, restore the
prior site if necessary and repeat the checks. Keep automated pulls and
corpus updates disabled throughout rollback.
