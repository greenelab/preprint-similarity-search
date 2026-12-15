#!/usr/bin/env bash
# Prepare an isolated release checkout, without installing jobs or restarting services.
set -euo pipefail
umask 022
cd "$(dirname "$0")/../.."
test ! -e venv
python3.12 -m venv venv
venv/bin/python -m pip install -r server/requirements.txt
venv/bin/python -m pip check
(cd server && ../venv/bin/python -m unittest -v test_service)
echo "Follow RELEASE.md to stage and validate data before enabling the service."
