# O01 native host QA

Automated acceptance: CI [48822642028](https://github.com/sguzman/orvexa/actions/runs/48822642028) at a6a2c8e. Four captured screenshots in [artifact 16543977146](https://github.com/sguzman/orvexa/actions/runs/48822642028/artifacts/16543977146), visually inspected 2026-12-11: light/dark, normal/narrow, selection visible, no obvious clipping. Native appearance is intentionally basic; transcript and send are placeholders until later campaigns.

Optional early host QA (actual host end-to-end QA is required in O09). No installation or deployment required. From a checkout, run:

```sh
nix run --no-update-lock-file .#desktop
```

For disposable data on fish:

```fish
set -l qa (mktemp -d)
env XDG_DATA_HOME=$qa nix run --no-update-lock-file .#desktop
env XDG_DATA_HOME=$qa nix run --no-update-lock-file .#desktop
```

1. Confirm the window appears on Hyprland, resize and toggle sidebar.
2. Create and rename a project and conversation; cancel a dialog.
3. Enter multiline text including accented characters and Unicode; switch conversations and return.
4. Close and relaunch using the same QA directory; check selection and draft.
5. Report any theme, focus, keyboard traversal or IME defects. Sending intentionally disabled.

Do not use production data for QA. No credentials or provider needed. Report pass/fail per item; retain QA directory if a defect needs investigation.
