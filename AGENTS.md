# Project instructions

Goal: an installable Windows Zhuyin IME with fuzzy phonetic matching and local personal vocabulary learning. The current Python HTTP app is a development prototype only.

- Keep all user-facing text in Traditional Chinese.
- Keep candidate search local and responsive; no per-keystroke cloud AI calls.
- Persist explicitly confirmed candidates immediately with SQLite transactions. Never claim a save succeeded before commit.
- Do not record arbitrary global keystrokes or save page drafts. Do not commit data/, databases, or personal backups.
- Preserve exact-match priority over incomplete and fuzzy matches when adding personal ranking.
- Use parameterized SQL and render user content with textContent rather than innerHTML.
- Keep forwarded development ports Private. Current server has no authentication and is not production-ready.
- Run python3 -m unittest -v after modifying search or persistence.
- Do not claim Windows integration, full lexicon coverage, backup import, or AI functionality until implemented and verified.
- Runtime databases in Codespaces are not permanent backups. Windows integration must place personal data in an appropriate per-user local directory and provide backup/restore.
