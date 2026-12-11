#!/usr/bin/env bash
# Run from repository root after committing both locks.
set -euo pipefail
test -f uv.lock && test -f flake.lock
pydantic=$(nix eval --no-update-lock-file --raw .#pydantic.drvPath)
pytest=$(nix eval --no-update-lock-file --raw .#pytest.drvPath)
test "$pydantic" != "$pytest"
printf 'pydantic=%s\npytest=%s\n' "$pydantic" "$pytest"
nix build --no-link --no-update-lock-file .#pydantic .#pytest
nix path-info --no-update-lock-file .#pydantic .#pytest
nix develop --no-update-lock-file -c python -m pytest
nix develop --offline --no-update-lock-file -c python -m pytest
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git ls-files -z | tar --null -T - -cf - | tar -xf - -C "$tmp"
printf '\n# source-only cache probe\n' >> "$tmp/src/orvexa/journal.py"
test "$pydantic" = "$(nix eval --offline --no-update-lock-file --raw "path:$tmp#pydantic.drvPath")"
test "$pytest" = "$(nix eval --offline --no-update-lock-file --raw "path:$tmp#pytest.drvPath")"
echo 'Source-only probe: both third-party derivation identities unchanged'
