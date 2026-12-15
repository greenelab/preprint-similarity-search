#!/usr/bin/env bash
# Existing installations only. Check an isolated candidate as the service user.
set -euo pipefail
if [[ $# -ne 1 || "$1" != /* || $EUID -eq 0 ]]; then
    echo "Run as the unprivileged worker with an absolute path to approved SHA256SUMS." >&2
    exit 2
fi
cd "$(dirname "$0")/.."
python_bin="${PSS_PYTHON:-/home/ubuntu/venv/bin/python}"
export PYTHONDONTWRITEBYTECODE=1
for path in . data data/{journals.tsv,kd_tree.pkl,pmc_map.pkl,word_model.wv.pkl} SAUCIE saucie_model; do
    if [[ ! -r "$path" || -w "$path" ]]; then
        echo "Worker must have read-only access to $path" >&2
        exit 1
    fi
done
bash deployment/update-data.bash data "$1"
"$python_bin" -m pip check
"$python_bin" - <<'PY'
from math import isfinite
from app_runner import app

response = app.test_client().post("/text", data=b"protein expression in human cells",
                                  content_type="text/plain")
if response.status_code != 200:
    raise SystemExit("Synthetic search failed")
result = response.get_json()
for key in ("paper_neighbors", "journal_neighbors"):
    if len(result[key]) != 10 or not all(isfinite(hit["distance"]) for hit in result[key]):
        raise SystemExit("Unexpected search output")
if not all(isfinite(result["coordinates"][key]) for key in ("x", "y")):
    raise SystemExit("Unexpected map coordinates")
print("Synthetic search returned ten papers, ten journals and finite coordinates.")
PY
