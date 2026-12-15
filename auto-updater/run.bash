#!/usr/bin/env bash
# Fail closed if an older host still calls this path.
echo "Automatic corpus updates are paused. See RELEASE.md." >&2
exit 1
