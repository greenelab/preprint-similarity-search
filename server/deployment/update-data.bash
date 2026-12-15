#!/usr/bin/env bash
# Stage and verify an immutable release without updating code or a live data path.
set -euo pipefail
: "${1:?Supply the candidate data directory}"
: "${2:?Supply a separately approved SHA256SUMS file}"
python "$(dirname "$0")/../release.py" verify "$1" "$2"
echo "Candidate verified. Follow RELEASE.md for staging and cutover."
