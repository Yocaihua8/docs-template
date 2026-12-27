#!/usr/bin/env bash
set -eu
dir=${BASH_SOURCE[0]%/*}
[ "$dir" != "${BASH_SOURCE[0]}" ] || dir=.
source "$dir/lib/run-docs.sh" check-docs-consistency "$@"
