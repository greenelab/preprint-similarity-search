#!/usr/bin/env bash
# Verify a trusted copy in place. No pulling, loading pickle files or publishing.
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "Usage: $0 DATA_DIRECTORY APPROVED_SHA256SUMS (see RELEASE.md)" >&2
    exit 2
fi
(
    cd -- "$1" || exit 1
    files=(journals.tsv kd_tree.pkl pmc_map.pkl word_model.wv.pkl)
    for name in "${files[@]}"; do
        [[ -f "$name" && -s "$name" && ! -L "$name" ]] || {
            echo "Missing, empty or linked $name" >&2
            exit 1
        }
    done
    sha256sum "${files[@]}"
) | cmp -s - "$2" || {
    echo "Data verification failed. Stop before loading the model." >&2
    exit 1
}
echo "All four data files match the approved snapshot."
