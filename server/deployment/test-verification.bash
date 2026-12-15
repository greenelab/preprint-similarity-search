#!/usr/bin/env bash
# Only synthetic files are used. Nothing is deserialized.
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/data"
(
    cd "$work/data"
    for file in journals.tsv kd_tree.pkl pmc_map.pkl word_model.wv.pkl; do
        printf '%s\n' "$file" > "$file"
    done
    sha256sum journals.tsv kd_tree.pkl pmc_map.pkl word_model.wv.pkl > ../SHA256SUMS
)
verify() {
    bash update-data.bash "$work/data" "$work/SHA256SUMS"
}
verify
printf 'changed\n' >> "$work/data/kd_tree.pkl"
if verify; then exit 1; fi
mv "$work/data/kd_tree.pkl" "$work/kd_tree.pkl"
if verify; then exit 1; fi
printf 'kd_tree.pkl\n' > "$work/kd_tree.pkl"
ln -s "$work/kd_tree.pkl" "$work/data/kd_tree.pkl"
if verify; then exit 1; fi
