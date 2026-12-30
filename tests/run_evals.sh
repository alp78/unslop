#!/usr/bin/env bash
# Run the test cases of one plugin with Claude Code, on your own account.
#
#   tests/run_evals.sh fr [options of "claude plugin eval"]
#
# The cases stay out of the plugin folders, so that nobody installs them. The
# script puts a copy of the plugin and its cases together in a temporary folder.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
name="unslop-${1:?fr or en}"
shift
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp -R "$root/plugins/$name" "$work/$name"
cp -R "$root/evals/$name" "$work/$name/evals"
claude plugin eval --no-publish "$@" "$work/$name"
mkdir -p "$root/evals/results"
if [ -d "$work/$name/evals/results" ]; then cp -R "$work/$name/evals/results" "$root/evals/results/$name-$(date +%Y%m%d-%H%M%S)"; fi
