# Commented code map

## Application: SnapBeforeLinkingWithOtherOS.py

`VERSION` is the current application version. Historical snapshots keep their
original version state; new changes are recorded in `VERSIONING.md`.

| Function/class | What it does and why |
| --- | --- |
| `application_path()` | Chooses the source path or installed frozen executable path so persistent logs survive one-file extraction cleanup. |
| `system_command_env()` | Returns normal source inheritance, or a copy restoring the pre-PyInstaller Linux library path for host `zfs` and `mail`. Never changes the parent environment. |
| `setup_logger()` | Builds main/error loggers with file and console handlers and returns the error-file path for final cleanup. |
| `setup_logger._build_logger()` | Configures handlers and disables propagation to avoid duplicate records. |
| `pick_log_folder()` | Tries the preferred log directory, then falls back to the system temporary directory. |
| `pick_log_folder._ensure_writable()` | Creates a small write-test file and removes it to test actual access. |
| `script_base_name()` | Sanitizes the installed script/executable basename for default log naming. |
| `CommandError` / `__init__()` | Keeps the failed command, exit code and output together so checked command failures stop the operation. |
| `run_cmd()` | Runs an argument-list subprocess, captures/logs output and raises on checked failures. Uses the system-command environment when frozen. |
| `get_newest_files()` | Selects the latest matching `.log` and `.err` to attach to a report. |
| `send_mail()` | Passes subject, recipient, attachments and body to the host mail command and returns its status. Uses the restored environment when frozen. |
| `print_separator()` | Adds a visual separator to normal or error logs. |
| `log_blank_line()` | Separates log sections with an empty record. |
| `WasMailSent()` | Records mail success or diagnostics without treating delivery as a snapshot operation. |
| `MailTo()` | Collects report text and relevant log attachments, sends them, and records the outcome. |
| `parse_older_than()` | Parses integer day/week/30-day-month durations for argparse. |
| `parse_name_note()` | Sanitizes both snapshot naming components and rejects empty results. |
| `parse_name_note._clean()` | Replaces disallowed token characters and trims surrounding underscores. |
| `snapshot_timestamp_now()` | Formats the current timestamp used when creating snapshots. |
| `parse_snapshot_ts()` | Parses the strict snapshot suffix so malformed dates cannot be selected for pruning. |
| `create_named_snapshot()` | Assembles one snapshot name and invokes checked `zfs snapshot` with an argument list. |
| `delete_named_snapshots()` | Lists snapshots, matches the exact dataset/name, retains newest matches, applies the age cutoff, and logs or executes deletion according to dry-run. |
| `delete_old_files()` | Groups matching logs by timestamp and applies age/count retention, respecting dry-run. |
| `main()` | Parses CLI/version/help, validates names, initializes logging, checks root, loads datasets, dispatches commands, sends optional reports and cleans logs. |

## Commands

| Command | Purpose and safeguards |
| --- | --- |
| `--help` / `--version` | Exit during argument parsing, before log setup or external commands. |
| `--command create` | Create one named snapshot per configured dataset. |
| `--command create+delete` | Create snapshots and then prune according to the requested retention; default zero retention can delete the new snapshots. |
| `--command delete-only` | Prune matching snapshots without creating new ones. |
| `--command dry-run` | Read/list and log proposed deletions; never call snapshot destruction. Logs are still written. |
| `zfs list` | Read snapshot names from the system. |
| `zfs snapshot` | Create a named snapshot after the root check. |
| `zfs destroy` | Destroy only the snapshots selected by the matching/retention logic. |
| `mail` | Send a requested report with log attachments; not a bundled mail server. |
| `python3 -m venv .venv` | Create an isolated local build environment, excluded from Git. |
| `python -m pip install -r dependencies.txt` | Install the pinned build toolchain and supporting packages in the venv. |
| `./build.sh` | Check Linux/Python/venv requirements, dependency consistency and tests; create the single-file artifact and check its help/version. Stops on failure. |
| `./build.sh --help` / `--version` | Describe the build interface or display the application version. |
| `python -m PyInstaller ...` | Package Python and imported libraries into `dist/`; the generated spec/work files go under `build/`. |
| `install -m 755 ...` / `sha256sum ...` | Copy only the tested executable into the tracked platform download directory and calculate its integrity checksum. |

All configuration flags and defaults are listed in README and the CLI help.
`snaplist` is a complete fictional dataset example, never a hard-coded input.

## Tests: tests/test_app.py

The module loads the current source without calling `main`. The unittest main
guard runs discovery when invoked directly. `BuildCompatibilityTests` checks the
packaged-runtime changes; `SnapshotSafetyTests` guards the existing storage logic.

| Test method | Why it exists |
| --- | --- |
| `test_source_application_path` | Preserve source-mode log placement. |
| `test_frozen_path_and_log_prefix` | Use the installed executable location and stable prefix. |
| `test_source_inherits_environment` | Avoid changing source-mode subprocess behavior. |
| `test_frozen_restores_library_path_without_changing_parent` | Preserve the caller's original library path and parent process state. |
| `test_frozen_removes_injected_library_path` | Exclude bundle libraries when no original path existed. |
| `test_zfs_uses_sanitized_child_environment` | Check command-environment plumbing without running ZFS. |
| `test_mail_uses_sanitized_child_environment` | Check mail-environment plumbing without sending mail. |
| `test_help_and_version_exit_before_side_effects` | Confirm help/version do not create logs or run commands. |
| `test_nonroot_guard_keeps_frozen_logs_outside_bundle` | Confirm permission failures persist in the install-side log directory and stop before storage operations. |
| `test_dry_run_and_retention_only_target_expected_snapshots` | Ensure dry-run skips destruction and retention excludes wrong datasets, prefixes and malformed dates. |
| `test_create_preserves_spaces_in_dataset_argument` | Keep a dataset containing spaces as one subprocess argument. |
