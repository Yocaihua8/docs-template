# Preserve the caller's flags and working directory when sourced.
template_text_hash() {
  (
    dir=${BASH_SOURCE[0]%/*}
    [ "$dir" != "${BASH_SOURCE[0]}" ] || dir=.
    source "$dir/run-docs.sh" lib/doclib "$1" "${2:-lf}"
  ) || return 1
}
