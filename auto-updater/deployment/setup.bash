#!/usr/bin/env bash
# Requires an existing R installation with ggplot2.
set -euo pipefail
cd "$(dirname "$0")/.."
Rscript -e 'library(ggplot2)'
test ! -e .venv
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
echo "Provision the approved static and previous-run data as described in RELEASE.md."
