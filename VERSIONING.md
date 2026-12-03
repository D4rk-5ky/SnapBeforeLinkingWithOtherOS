# Version history

## 0.0.1 — 2026-12-02

First explicitly versioned build; earlier history had no application version.

- Add a Python 3 venv/PyInstaller build, pinned build dependency, build instructions,
  source tests, and a downloadable Linux x86-64 executable on `next`.
- Add `--version` to the application and correct the `create+delete` help text.
- Keep frozen-app logs next to the installed executable (with the existing temp
  fallback), instead of PyInstaller's temporary extraction directory.
- Restore the original Linux library path for external `zfs` and `mail` processes
  when frozen. Source execution keeps normal environment inheritance.
- Document every function/command, complete CLI usage and supplied disclaimers.
- Ignore venvs, build/dist/spec files, caches, logs and local dataset settings.

Snapshot creation, matching, retention, dry-run and root requirements are unchanged.
The earlier privacy rewrite is not a new release and keeps its historical snapshots.

Future versions increment by exactly 0.0.1, with 0.0.99 rolling over to 0.1.0.
