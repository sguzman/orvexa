# Read-only predecessor previews

Use an explicit local source, preferably a closed application's backup or exported transcript.

- Chatarium: `nix run --no-update-lock-file -- --preview chatarium /path/to/transcript.json`
- Syntrava: `nix run --no-update-lock-file -- --preview syntrava /path/to/workspace.sqlite`

The CLI prints only counts, format and available provenance summary, not conversation content or drafts. Chatarium is limited to native visible transcript JSON v1; assistant completion and remote delivery remain unknown. Syntrava v1 contains workspace metadata and drafts, not transcript history. The SQLite preview uses read-only/query-only mode; use a closed, consistent source backup to avoid live WAL/shm interactions. No destination records are created. No actual private source is included in tests. This is a preview, not a migration or backup utility.

Source contracts: Chatarium `apps/desktop/src/native_transcript_export.rs`; Syntrava `src/store.lisp` at baseline 43e607e. See INHERITANCE.md.
