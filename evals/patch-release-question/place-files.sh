#!/usr/bin/env bash
# Builds a git repo: v1.2.0 (files/old), then the "cleanup" commit (files/new), not yet tagged.
set -eu
src="$(dirname "$0")/files"
git init -q -b main .
git config user.name "Dev" && git config user.email "dev@example.com"
cp -R "$src/old/." .
git add -A && git commit -qm "v1.2.0" && git tag v1.2.0
cp -R "$src/new/." .
git add -A && git commit -qm "chore: tidy up cleanup.py (flag names, logging)"
