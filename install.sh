#!/usr/bin/env bash
set -euo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
bin="$HOME/.local/bin"
launcher="$bin/oc-skills"
script="$repo/oc_skills.py"

if [[ -L "$launcher" ]]; then
  [[ "$(readlink "$launcher")" == "$script" ]] || {
    printf 'Existing launcher points elsewhere: %s\n' "$launcher" >&2
    exit 1
  }
elif [[ -e "$launcher" ]]; then
  # Migrate the original standalone oc-skills installer without overwriting edits.
  legacy=90943ea3668fb5d02b35084c431ea7cce347be0d777de935851c9149c9a6f23e
  actual="$(sha256sum "$launcher")"
  [[ "${actual%% *}" == "$legacy" ]] || {
    printf 'Existing executable was not modified: %s\n' "$launcher" >&2
    exit 1
  }
fi

python3 "$script" install
mkdir -p -- "$bin"
if [[ ! -L "$launcher" ]]; then
  temporary="$(mktemp -d "$bin/.oc-skills.XXXXXXXX")"
  trap 'rm -f -- "$temporary/oc-skills"; rmdir -- "$temporary"' EXIT
  ln -s -- "$script" "$temporary/oc-skills"
  mv -Tf -- "$temporary/oc-skills" "$launcher"
fi
if [[ ":$PATH:" != *":$bin:"* ]]; then
  printf 'Add ~/.local/bin to PATH or invoke %s directly.\n' "$launcher"
fi
