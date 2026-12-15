#!/usr/bin/env bash
# Build a candidate release offline, without repository or production credentials.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${PSS_PMC_ARCHIVES:?Set the path to approved local XML archives}"
: "${VIRTUAL_ENV:?Activate the updater environment first}"
export PSS_PMC_ARCHIVES
previous=$(realpath data/last_run/output)
run=$(mktemp -d "$PWD/data/candidate.XXXXXXXX")
mkdir "$run/input" "$run/output"
for name in embeddings_full global_token_counts pmc_oa_file_list pmc_tsne_square; do
    test -f "$previous/$name.tsv"
    ln -s "$previous/$name.tsv" "$run/input/"
done
# Refuse parallel runs and never overwrite the last known good release.
ln -sT "$run" data/current_run
trap 'unlink data/current_run' EXIT
python main.py
release="$run/output/deployment"
cp data/static/words.npy data/static/words.json "$release/"
export PSS_DATA_DIR="$release"
python ../server/tests.py "$run/output/embeddings_full.tsv"
python ../server/release.py manifest "$release" > "$run/SHA256SUMS"
python ../server/release.py verify "$release" "$run/SHA256SUMS"
echo "Review candidate $run. No data or code was promoted."
