#!/usr/bin/env bash
# Called by the Bash 3.2-compatible entrypoints. No per-file shell processes.
set -eu
entry=$1
shift
base=${BASH_SOURCE[0]%/*}
script=$base/../$entry.py
runtime=()

case "$OSTYPE" in
  msys*|mingw*|cygwin*)
    if command -v py >/dev/null 2>&1; then runtime=(py -3); fi
    # Convert paths only. MSYS guessing would also rewrite --set KEY=/api/v1.
    export MSYS2_ARG_CONV_EXCL='*'
    script=$(cygpath -m -- "$script")
    args=()
    path_arg=0
    for arg in "$@"; do
      if [ "$path_arg" = 1 ]; then
        case "$arg" in /*) arg=$(cygpath -m -- "$arg") ;; esac
        path_arg=0
      else
        case "$arg" in
          --target|--values-file) path_arg=1 ;;
          --target=/*|--values-file=/*) arg="${arg%%=*}=$(cygpath -m -- "${arg#*=}")" ;;
          /*) if [ "$entry" != init-docs ]; then arg=$(cygpath -m -- "$arg"); fi ;;
        esac
      fi
      args+=("$arg")
    done
    if [ "$#" -gt 0 ]; then set -- "${args[@]}"; fi
    ;;
esac
if [ "${#runtime[@]}" = 0 ]; then
  if command -v python3 >/dev/null 2>&1; then runtime=(python3)
  elif command -v python >/dev/null 2>&1; then runtime=(python)
  else printf '需要 Python 3.8+，请确认 python3 可用。\n' >&2; exit 2
  fi
fi
exec "${runtime[@]}" -BEsS -X utf8 "$script" "$@"
