# Development and caching contract

Linux x86_64 first, Python 3.12 (initial compatibility choice, not a permanent constraint). Use uv to resolve and maintain the Python lockfile and uv2nix/pyproject.nix for per-package Nix derivations. Nixpkgs provides interpreter/native libraries and tooling. Upstream reference: https://pyproject-nix.github.io/uv2nix/usage/getting-started.html.

## Bootstrap (engineering-owned)

Until both locks are genuinely generated and checked in, only the bootstrap shell is intended to work. CI can resolve candidate locks and publish the exact files/logs; a maintainer must commit them before declaring O00 complete. Do not fabricate or hand-edit dependency hashes.

```sh
nix develop .#bootstrap -c uv lock
nix flake lock
git add uv.lock flake.lock
```

Normal use after locks exist:

```sh
nix develop --no-update-lock-file
python -m pytest
orvexa
nix build --no-update-lock-file
```

Run Python directly in the Nix shell; do not use uv run or pip to provision another environment. uv is for lock maintenance (e.g. uv add --no-sync), not installing dependencies. The editable root resolves against checkout. Runtime and test/dev envs use the same locked third-party package set. Prefer wheels; source packages may require specific Nix overrides. GTK/native stack to be introduced in O01.

## Cache gate

- Prove separate pydantic and pytest derivations and outputs, not just a combined virtualenv.
- Source-only edit: same third-party drvPaths, existing dev shell sees edited source without rebuild. Warm shell reentry and offline run after closure realized.
- Adding/updating dependencies: only new or affected derivations change; shared transitive inputs may legitimately invalidate dependents. Test in a disposable copy, never mutate committed locks to benchmark.
- Record cold/warm wall times, Nix store refs and actual substitute/build logs. Local cache is not proof of remote binary cache publication; establish remote cache separately if needed.
- No automatic remote cache push or credential provisioning. No floating lock inputs accepted at exit.

Candidate check script runs in Linux CI after locks exist. It does not establish cross-machine substitution or dependency update invariance by itself; record those separately.
