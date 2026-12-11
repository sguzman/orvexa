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

# Verify a real source edit is visible without reentering the existing shell.
nix develop --offline --no-update-lock-file -c bash -eu -c '
  file=src/orvexa/__init__.py
  backup=$(mktemp)
  cp "$file" "$backup"
  trap '\''cp "$backup" "$file"; rm -f "$backup"'\'' EXIT
  python -c "import orvexa; assert not hasattr(orvexa, \"_cache_probe\")"
  printf "\n_cache_probe = 314159\n" >> "$file"
  python -c "import orvexa; assert orvexa._cache_probe == 314159"
'
git diff --exit-code -- src/orvexa/__init__.py
echo 'Editable shell: source edit immediately visible without rebuilding'

# Add one independent leaf dependency in the disposable copy only.
# uv must retain existing compatible versions; no upgrades or sync.
(
  cd "$tmp"
  git init -q
  git add .
  nix develop .#bootstrap --no-update-lock-file -c uv add --no-sync 'six==1.17.0'
  git add pyproject.toml uv.lock
  test "$pydantic" = "$(nix eval --no-update-lock-file --raw .#pydantic.drvPath)"
  test "$pytest" = "$(nix eval --no-update-lock-file --raw .#pytest.drvPath)"
  result=$(nix build --no-link --print-out-paths --no-update-lock-file .#default)
  "$result/bin/python" -c 'import six; assert six.__version__ == "1.17.0"'
)
echo 'Independent addition: six realized, existing Pydantic and pytest derivations unchanged'
