# SnapBeforeLinkingWithOtherOS

Version **0.0.1**. A Linux Python utility that creates and prunes ZFS snapshots,
cleans its logs, and optionally sends email reports. It does not perform ZFS
send/receive itself; use it as a separate step in your replication workflow.

## ⚠️ Disclaimer / Liability

**Use this script at your own risk.**

The author takes **no responsibility or liability** for any data loss, service disruption, misconfiguration, service outage, missed backups, credential exposure, or other damage that may occur from using this script.

Before running it in production, you **must**:

- Read the entire source code
- Understand exactly what it does (and what it does *not* do)
- Review and adapt it to your own environment
- Test it carefully in a non‑production setup

By using this script, **you accept full responsibility** for its effects.

⚠️ AI-assisted / vibe-coded experimental software. Use at your own risk.

## Disclaimer

This project is AI-assisted / vibe-coded software created as a hobby project. It has not been professionally audited and may contain bugs, unsafe behavior, data-loss issues, security problems, or incorrect assumptions.

You are responsible for reviewing the code, testing it in a safe environment, making backups, and understanding what it does before using it on real data. The author is not responsible for damage, data loss, broken systems, security issues, or other problems caused by using this software.

## Install and run

Choose the Python source or the packaged executable. Both expose the same flags.

### Python source

Use **Python 3.10+**. The app uses only the standard library, so running the source
does not require pip packages. ZFS must be installed on the host. A `mail`
implementation supporting `--attach` is needed only for email notifications.

```bash
python3 SnapBeforeLinkingWithOtherOS.py --help
python3 SnapBeforeLinkingWithOtherOS.py --version
```

### Linux x86-64 executable

Download the [executable](https://github.com/D4rk-5ky/SnapBeforeLinkingWithOtherOS/raw/refs/heads/next/downloads/linux-x86_64/SnapBeforeLinkingWithOtherOS)
and [SHA256SUMS.txt](https://github.com/D4rk-5ky/SnapBeforeLinkingWithOtherOS/raw/refs/heads/next/downloads/linux-x86_64/SHA256SUMS.txt)
into the same directory, then run:

```bash
sha256sum --check SHA256SUMS.txt
chmod +x SnapBeforeLinkingWithOtherOS
./SnapBeforeLinkingWithOtherOS --help
./SnapBeforeLinkingWithOtherOS --version
```

The executable bundles Python, but still requires the host's ZFS tools and,
optionally, `mail`. It is built and tested on **Linux x86-64 with glibc 2.43**;
older glibc compatibility is not claimed. For a different Linux environment,
follow [BUILDING.md](BUILDING.md) to create a Python 3 venv, install
[dependencies.txt](dependencies.txt), and build with PyInstaller on that system.
The included binary has no setuid bits or capabilities; run it through `sudo`
only when you intend to operate on storage. No Windows executable is provided.

## Dataset configuration

Supply a text file with one ZFS dataset per line. Blank lines are ignored;
comments are not supported. Spaces within a dataset name are retained. The
tracked `snaplist` contains fictional examples only:

```text
tank/example-data
tank/example-apps
tank/example-apps/service-a
tank/example-apps/service-b
tank/example-backups
tank/example-data with spaces
```

Keep your real list outside Git or in the ignored `datasets.local.txt` file.
Always pass its path with `--datasets-file`; no dataset list is embedded in the
executable. All ZFS operations require root. Help and version do not.

## Commands

These examples use the executable. For source execution, replace
`./SnapBeforeLinkingWithOtherOS` with `python3 SnapBeforeLinkingWithOtherOS.py`.

Create snapshots:

```bash
sudo ./SnapBeforeLinkingWithOtherOS --command create \
  --datasets-file datasets.local.txt --name BeforeReplication --note run
```

Preview pruning (no snapshot destruction):

```bash
sudo ./SnapBeforeLinkingWithOtherOS --command dry-run \
  --datasets-file datasets.local.txt --name BeforeReplication \
  --older-than 7d --retain-count 10
```

Create and then prune:

```bash
sudo ./SnapBeforeLinkingWithOtherOS --command create+delete \
  --datasets-file datasets.local.txt --name BeforeReplication --note run \
  --older-than 7d --retain-count 10
```

Prune only:

```bash
sudo ./SnapBeforeLinkingWithOtherOS --command delete-only \
  --datasets-file datasets.local.txt --name BeforeReplication \
  --older-than 7d --retain-count 10
```

Add `--send-mail user@example.com` to send a failure report. Add
`--mail-on-success` as well to also report success. The report can contain dataset
names and command output, so use a recipient you intend to share that data with.
Mail delivery uses the system's configured `mail` command; the app stores no
SMTP password or account configuration.

## Flags

| Flag | Meaning |
| --- | --- |
| `-h`, `--help` | Show usage and exit without storage operations. |
| `--version` | Print the app version and exit. |
| `-c`, `--command` | Required: `create`, `create+delete`, `delete-only`, `dry-run`. |
| `-d`, `--datasets-file` | Required: path to the dataset list. |
| `-n`, `--name` | Required: snapshot name prefix, also used to select snapshots for pruning. |
| `--note` | Snapshot note; default `run`. Ignored when selecting snapshots to prune. |
| `-o`, `--older-than` | Optional cutoff: `Nd`, `Nw`, or `Nm`; months are 30 days. |
| `-r`, `--retain-count` | Number of newest matching snapshots to keep; default `0`. Negative inputs become `0`. |
| `-l`, `--log-prefix` | Log filename prefix; default is the source/executable basename. |
| `-m`, `--send-mail EMAIL` | Email reports on failure. |
| `-mos`, `--mail-on-success` | Also email on success when a recipient is configured. |

## Snapshot selection and retention

Snapshots use `<dataset>@<Name>_<Note>_<YYYY-MM-DD_HH_MM_SS>`. Name and note
characters outside letters, numbers, `.`, `_` and `-` become underscores.

Pruning matches the exact dataset and sanitized name prefix, requires a note,
and parses a valid ending timestamp. Nonmatching snapshots are excluded.
Retention applies separately to each dataset: keep the newest `--retain-count`,
then prune the other matching snapshots if older than the supplied age cutoff.
With no cutoff, all matching snapshots beyond the retained count are deleted.
**With both defaults, pruning deletes all matches, including a snapshot just
created by `create+delete`.** Set retention explicitly and review dry-run output.

## Logs and dry-run behavior

The app writes timestamped `.log` and `.err` files under `logs/` beside the source
script or installed executable. If that location is not writable, it uses
`<system-temp>/<app-basename>/`. Frozen builds do not write persistent logs in
PyInstaller's temporary extraction directory. The existing age/count settings
also apply to log cleanup after successful operations. Empty `.err` files are
removed at exit.

Dry-run skips snapshot destruction and retention deletion, but still reads ZFS
state and writes logs; an empty `.err` can still be removed. Non-root runs log
the permission error and exit before ZFS operations. Email reports include the
latest `.log` and a nonempty `.err`, when present. Review logs before sharing.

## Build and development

See [BUILDING.md](BUILDING.md) for venv setup, dependencies, tests, PyInstaller,
platform limits and download packaging. [commented_code_map.md](commented_code_map.md)
explains the functions and commands. Past changes belong in
[VERSIONING.md](VERSIONING.md).

The selected executable is tracked in `downloads/`. Venvs, `build/`, `dist/`,
caches, logs and local dataset configuration are excluded by `.gitignore`.

## License

No license is implied for the original application unless explicitly added.
Bundled third-party components retain their own licenses; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and `licenses/`.
