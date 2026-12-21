#!/usr/bin/env bash
# Builds a git repo: release v2.3.0 (files/old), then the unreleased work (files/new) in two commits.
set -eu
src="$(dirname "$0")/files"
git init -q -b main .
git config user.name "Dev" && git config user.email "dev@example.com"
cp -R "$src/old/." .
git add -A && git commit -qm "Release 2.3.0" && git tag v2.3.0
rm -rf textkit
cp -R "$src/new/." .
git add -A && git commit -qm "refactor: consistent naming across textkit"
echo "# lowercase option" >> textkit/__init__.py
git add -A && git commit -qm "feat: lowercase option for slugify"
