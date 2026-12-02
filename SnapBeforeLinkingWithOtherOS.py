#!/usr/bin/python3
import os
import re
import datetime
import logging
import subprocess
import argparse
import glob
import sys
from typing import List, Tuple, Optional
import tempfile

VERSION = "0.0.1"


def application_path() -> str:
    """Use the installed executable location for persistent logs in frozen builds."""
    return os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)


def system_command_env():
    """Restore Linux's original library lookup for external zfs/mail commands."""
    if not getattr(sys, "frozen", False):
        return None  # Preserve normal environment inheritance when run from source.
    env = os.environ.copy()
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is None:
        env.pop("LD_LIBRARY_PATH", None)
    else:
        env["LD_LIBRARY_PATH"] = original
    return env


def setup_logger(log_folder: str, log_date: str, prefix: str) -> Tuple[logging.Logger, logging.Logger, str]:
    """
    Creates two loggers:
      - main logger: INFO to console, DEBUG to .log
      - error logger: ERROR to console and ERROR to .err

    Returns: (logger, error_logger, err_filepath)
    """
    os.makedirs(log_folder, exist_ok=True)

    log_filepath = os.path.join(log_folder, f"{prefix}-Date-{log_date}.log")
    err_filepath = os.path.join(log_folder, f"{prefix}-Date-{log_date}.err")

    fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    def _build_logger(name: str, level: int, handlers: List[logging.Handler]) -> logging.Logger:
        lg = logging.getLogger(name)
        lg.setLevel(level)
        lg.propagate = False
        if lg.handlers:
            lg.handlers.clear()
        for h in handlers:
            h.setFormatter(fmt)
            lg.addHandler(h)
        return lg

    file_h = logging.FileHandler(log_filepath)
    file_h.setLevel(logging.DEBUG)

    console_h = logging.StreamHandler()
    console_h.setLevel(logging.INFO)

    logger = _build_logger(
        name=f"{prefix}",
        level=logging.DEBUG,
        handlers=[file_h, console_h],
    )

    err_file_h = logging.FileHandler(err_filepath)
    err_file_h.setLevel(logging.ERROR)

    err_console_h = logging.StreamHandler()
    err_console_h.setLevel(logging.ERROR)

    error_logger = _build_logger(
        name=f"{prefix}Error",
        level=logging.ERROR,
        handlers=[err_file_h, err_console_h],
    )

    return logger, error_logger, err_filepath


def pick_log_folder(script_log_folder: str, tmp_name: str) -> str:
    """
    Log folder selection policy:
      1) Prefer <script_dir>/logs if it is writable or can be created (root OR non-root)
      2) Fall back to /tmp/<tmp_name>
    """
    tmp_folder = os.path.join(tempfile.gettempdir(), tmp_name)

    def _ensure_writable(path: str) -> bool:
        try:
            os.makedirs(path, exist_ok=True)
            test_path = os.path.join(path, ".write_test")
            with open(test_path, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(test_path)
            return True
        except Exception:
            return False

    if _ensure_writable(script_log_folder):
        return script_log_folder

    os.makedirs(tmp_folder, exist_ok=True)
    return tmp_folder


def script_base_name() -> str:
    """Return script name without extension, safe for filenames."""
    base = os.path.splitext(os.path.basename(application_path()))[0]
    return re.sub(r"[^A-Za-z0-9._-]+", "_", base)


class CommandError(RuntimeError):
    def __init__(self, cmd, returncode, stdout, stderr):
        super().__init__(f"Command failed ({returncode}): {' '.join(cmd)}")
        self.cmd = cmd
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def run_cmd(
    cmd,
    logger: logging.Logger | None = None,
    error_logger: logging.Logger | None = None,
    check: bool = True,
    log_stdout: bool = True,
    log_stderr: bool = True,
):
    if logger:
        logger.debug(f"Running command: {' '.join(cmd)}")

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        env=system_command_env(),
    )

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()

    if proc.returncode == 0:
        if logger and log_stdout and stdout:
            logger.debug(f"Command stdout:\n{stdout}")
    else:
        if error_logger:
            error_logger.error(f"Command failed (rc={proc.returncode}): {' '.join(cmd)}")
            if log_stderr and stderr:
                error_logger.error(f"stderr:\n{stderr}")
            if log_stdout and stdout:
                error_logger.error(f"stdout:\n{stdout}")

        if check:
            raise CommandError(cmd, proc.returncode, stdout, stderr)

    return proc


def get_newest_files(log_dir: str, prefix: str):
    files = glob.glob(os.path.join(log_dir, f"{prefix}*"))
    files.sort(key=os.path.getmtime, reverse=True)

    newest_log = None
    newest_err = None

    for file in files:
        ext = os.path.splitext(file)[-1][1:]
        if ext == "log" and not newest_log:
            newest_log = file
        elif ext == "err" and not newest_err:
            newest_err = file
        if newest_log and newest_err:
            break

    return newest_log, newest_err


def send_mail(subject, body, recipient, attachment_files=None):
    mail_command = ['mail', '-s', subject, recipient]
    if attachment_files:
        for file in attachment_files:
            mail_command.extend(['--attach', file])

    process = subprocess.Popen(mail_command, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                               env=system_command_env())
    _, stderr_output = process.communicate(input=body.encode())
    return process.returncode, stderr_output.decode().strip()


def print_separator(logger, error_logger=None):
    separator_length = 20
    separator = "\n\n" + "-" * separator_length + "\n"
    if error_logger:
        error_logger.error(separator)
    else:
        logger.info(separator)


def log_blank_line(logger: logging.Logger):
    logger.info("")


def WasMailSent(logger, error_logger, MailExitCode, popenstderr):
    if MailExitCode == 0:
        print_separator(logger)
        logger.info('Mail was sent successfully')
    else:
        print_separator(logger, error_logger)
        error_logger.error('There was an error sending the mail')
        error_logger.error('This is what popen said')
        error_logger.error('')
        error_logger.error(popenstderr)
        error_logger.error('')
        error_logger.error('----------')


def MailTo(
    logger,
    error_logger,
    recipient,
    log_folder: str,
    prefix: str,
    subject: str,
    intro: str = "",
):
    log_blank_line(logger)
    logger.info("Preparing email report...")

    newest_log, newest_err = get_newest_files(log_folder, prefix)
    attachment_files = []
    body = ""

    if intro:
        body += intro.strip() + "\n\n"

    # attach .err only if non-empty
    if newest_err and os.path.isfile(newest_err) and os.path.getsize(newest_err) > 0:
        attachment_files.append(newest_err)
        with open(newest_err, 'r', encoding="utf-8") as err_file:
            body += "----------\n\n.err file\n" + err_file.read()

    if newest_log and os.path.isfile(newest_log):
        attachment_files.append(newest_log)
        with open(newest_log, 'r', encoding="utf-8") as log_file:
            body += "----------\n\n.log file\n" + log_file.read()

    mail_exit_code, stderr_output = send_mail(subject, body, recipient, attachment_files)
    WasMailSent(logger, error_logger, mail_exit_code, stderr_output)


def parse_older_than(value: str) -> datetime.timedelta:
    pattern = r'^(\d+)([dwm])$'
    match = re.match(pattern, value)
    if not match:
        raise argparse.ArgumentTypeError("Invalid value for --older-than. Use format 'Nd', 'Nw', or 'Nm' (N=integer).")

    num = int(match.group(1))
    unit = match.group(2)

    if unit == 'd':
        return datetime.timedelta(days=num)
    if unit == 'w':
        return datetime.timedelta(weeks=num)
    if unit == 'm':
        return datetime.timedelta(days=num * 30)
    raise argparse.ArgumentTypeError("Invalid value for --older-than. Use format 'Nd', 'Nw', or 'Nm' (N=integer).")


def parse_name_note(name: str, note: str) -> tuple[str, str]:
    """
    Enforce safe snapshot tokens (no spaces, no @, no /, etc).
    """
    def _clean(token: str) -> str:
        token = token.strip()
        token = re.sub(r"[^A-Za-z0-9._-]+", "_", token)
        token = token.strip("_")
        if not token:
            raise ValueError("name/note became empty after sanitizing")
        return token

    return _clean(name), _clean(note)


def snapshot_timestamp_now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d_%H_%M_%S")


def parse_snapshot_ts(ts: str) -> datetime.datetime:
    # YYYY-MM-DD_HH_MM_SS
    return datetime.datetime.strptime(ts, "%Y-%m-%d_%H_%M_%S")


def create_named_snapshot(
    logger: logging.Logger,
    error_logger: logging.Logger,
    dataset: str,
    name: str,
    note: str,
) -> str:
    ts = snapshot_timestamp_now()
    snap = f"{dataset}@{name}_{note}_{ts}"
    run_cmd(["zfs", "snapshot", snap], logger=logger, error_logger=error_logger, check=True)
    logger.info(f"[{dataset}] Created snapshot: {snap}")
    return snap


def delete_named_snapshots(
    logger: logging.Logger,
    error_logger: logging.Logger,
    dataset: str,
    name: str,
    older_than: Optional[datetime.timedelta],
    retain_count: int,
    dry_run: bool,
) -> None:
    """
    Matches snapshots like:
      dataset@<Name>_<Note>_<YYYY-MM-DD_HH_MM_SS>

    IMPORTANT:
      - It matches by "<Name>_" prefix
      - It ignores the Note during matching/deletion decisions
      - It uses the parsed timestamp for older-than cutoff
    """
    # Full: <dataset>@<name>_<note>_<ts>
    # Delete logic ignores <note>, but still requires _<ts> at the end.
    snap_regex = re.compile(
        rf"^(?P<full>{re.escape(dataset)}@)(?P<name>{re.escape(name)})_(?P<note>.+)_(?P<ts>\d{{4}}-\d{{2}}-\d{{2}}_\d{{2}}_\d{{2}}_\d{{2}})$"
    )

    proc = run_cmd(
        ["zfs", "list", "-H", "-t", "snapshot", "-o", "name", dataset],
        logger=logger,
        error_logger=error_logger,
        check=True,
    )
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not lines:
        return

    snaps: list[tuple[datetime.datetime, str]] = []
    for s in lines:
        m = snap_regex.match(s)
        if not m:
            continue
        try:
            ts = parse_snapshot_ts(m.group("ts"))
        except Exception as e:
            error_logger.error(f"Skipping snapshot with bad timestamp: {s} ({e})")
            continue
        snaps.append((ts, s))

    if not snaps:
        logger.info(f"[{dataset}] No snapshots found for name='{name}'.")
        return

    # newest first
    snaps.sort(key=lambda x: x[0], reverse=True)

    keep_set = set()
    if retain_count > 0:
        keep_set = set(s for _, s in snaps[:retain_count])

    cutoff = None
    if older_than:
        cutoff = datetime.datetime.now() - older_than

    if cutoff is not None:
        to_delete = [s for ts, s in snaps if (s not in keep_set and ts < cutoff)]
        logger.info(
            f"[{dataset}] name={name} matched={len(snaps)} retain={retain_count} cutoff={cutoff.isoformat()} delete={len(to_delete)}"
        )
    else:
        to_delete = [s for _, s in snaps if s not in keep_set]
        logger.info(
            f"[{dataset}] name={name} matched={len(snaps)} retain={retain_count} (no cutoff) delete={len(to_delete)}"
        )

    if to_delete:
        log_blank_line(logger)

    total_delete = 0
    for snap_name in to_delete:
        if dry_run:
            logger.info(f"[DRY-RUN] Would delete snapshot: {snap_name}")
        else:
            run_cmd(["zfs", "destroy", snap_name], logger=logger, error_logger=error_logger, check=True)
            logger.info(f"[{dataset}] Deleted snapshot: {snap_name}")
        total_delete += 1

    log_blank_line(logger)
    if dry_run:
        logger.info(f"[{dataset}] DRY-RUN complete. Snapshots that WOULD be deleted: {total_delete}")
    else:
        logger.info(f"[{dataset}] Pruning done. Deleted total: {total_delete}")


def delete_old_files(
    logger: logging.Logger,
    error_logger: logging.Logger,
    log_folder: str,
    prefix: str,
    older_than: Optional[datetime.timedelta],
    retain_count: int,
    dry_run: bool,
) -> None:
    if older_than is None and retain_count <= 0:
        return

    os.makedirs(log_folder, exist_ok=True)

    date_pattern = re.compile(
        rf"{re.escape(prefix)}[-_][Dd]ate[-_]?(?P<ts>\d{{4}}-\d{{2}}-\d{{2}}_\d{{2}}_\d{{2}}_\d{{2}})\.(?P<ext>log|err)$"
    )

    files_by_ts: dict[datetime.datetime, List[str]] = {}

    for filename in os.listdir(log_folder):
        m = date_pattern.search(filename)
        if not m:
            continue
        ts_str = m.group("ts")
        try:
            ts = datetime.datetime.strptime(ts_str, "%Y-%m-%d_%H_%M_%S")
        except ValueError:
            continue
        files_by_ts.setdefault(ts, []).append(filename)

    if not files_by_ts:
        return

    all_dates = sorted(files_by_ts.keys(), reverse=True)

    keep_set = set()
    if retain_count > 0:
        keep_set = set(all_dates[:retain_count])

    if older_than is not None:
        cutoff = datetime.datetime.now() - older_than
        eligible = [d for d in all_dates if (d not in keep_set and d < cutoff)]
    else:
        eligible = [d for d in all_dates if (d not in keep_set)]

    for d in eligible:
        for filename in files_by_ts.get(d, []):
            path_to_file = os.path.join(log_folder, filename)
            if dry_run:
                logger.info(f"[DRY-RUN] Would delete log file: {filename}")
            else:
                try:
                    os.remove(path_to_file)
                    logger.info(f"Deleted file: {filename}")
                except Exception as e:
                    error_logger.error(f"Failed to delete file: {filename}. Error: {e}")


def main():
    default_script_name = script_base_name()

    parser = argparse.ArgumentParser(
        description="Create/prune ZFS snapshots named <Name>_<Note>_<YYYY-MM-DD_HH_MM_SS> (delete ignores Note, uses date)."
    )
    parser.add_argument('--version', action='version', version=f'%(prog)s {VERSION}')

    parser.add_argument(
        '-c', '--command',
        choices=['create', 'create+delete', 'delete-only', 'dry-run'],
        required=True,
        help="create = create snapshots only | create+delete = create then prune | delete-only = prune only | dry-run = show what would be pruned"
    )

    parser.add_argument('-d', '--datasets-file', required=True,
                        help='Path to the file containing the dataset names')

    # NEW: naming controls
    parser.add_argument('-n', '--name', required=True,
                        help="Snapshot Name token (used as prefix).")

    parser.add_argument('--note', default="run",
                        help="Snapshot Note token (ignored for matching/pruning). Default: run")

    parser.add_argument('-o', '--older-than', type=parse_older_than, required=False,
                        help="Delete snapshots/logs older than 'Nd', 'Nw', or 'Nm' (N=integer)")

    parser.add_argument('-r', '--retain-count', type=int, default=0,
                        help='Number of newest snapshots to retain (default: 0)')

    parser.add_argument('-l', "--log-prefix", default=default_script_name,
                        help="Prefix used for log file names (default: script filename)")

    parser.add_argument('-m', '--send-mail', metavar='EMAIL',
                        help='Send an email notification to the specified email address')

    parser.add_argument(
        "-mos",
        "--mail-on-success",
        action="store_true",
        help="Also send email when the run completes successfully (default: mail on error only)",
    )

    args = parser.parse_args()

    prefix = args.log_prefix
    retain_count = max(int(args.retain_count or 0), 0)
    older_than = args.older_than

    # sanitize name/note for safe snapshot tokens
    try:
        snap_name, snap_note = parse_name_note(args.name, args.note)
    except Exception as e:
        print(f"Invalid --name/--note: {e}", file=sys.stderr)
        sys.exit(2)

    log_date = datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')

    SCRIPT_DIR = os.path.dirname(application_path())
    preferred_log_folder = os.path.join(SCRIPT_DIR, "logs")
    log_folder = pick_log_folder(preferred_log_folder, tmp_name=default_script_name)

    logger, error_logger, err_filepath = setup_logger(log_folder, log_date, prefix)

    if os.geteuid() != 0:
        msg = (
            "This script must be run as root (sudo). "
            f"Logs were written to: {log_folder} (fallback, because not root)."
        )
        error_logger.error(msg)

        try:
            if args.send_mail:
                MailTo(
                    logger, error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=prefix,
                    subject="Snapshot run FAILED (not root) - logs attached",
                    intro=msg,
                )
        except Exception as mail_e:
            error_logger.error(f"Additionally failed to send mail: {mail_e}")

        sys.exit(1)

    with open(args.datasets_file, "r", encoding="utf-8") as file:
        datasets = [ln.strip() for ln in file.read().splitlines() if ln.strip()]

    dry_run = (args.command == 'dry-run')
    success = False

    try:
        if args.command == 'create':
            print_separator(logger)
            logger.info("Creating snapshots...")
            print_separator(logger)
            for dataset in datasets:
                create_named_snapshot(logger, error_logger, dataset, snap_name, snap_note)
                print_separator(logger)
            logger.info("Snapshot create completed.")
            success = True

        elif args.command in ('create+delete', 'delete-only', 'dry-run'):
            if args.command == 'create+delete':
                print_separator(logger)
                logger.info("Creating snapshots (before prune)...")
                print_separator(logger)
                for dataset in datasets:
                    create_named_snapshot(logger, error_logger, dataset, snap_name, snap_note)
                    print_separator(logger)

            print_separator(logger)
            if dry_run:
                logger.info("Starting snapshot prune (dry-run)...")
            else:
                logger.info("Starting snapshot prune...")
            print_separator(logger)

            for dataset in datasets:
                delete_named_snapshots(
                    logger, error_logger,
                    dataset=dataset,
                    name=snap_name,
                    older_than=older_than,
                    retain_count=retain_count,
                    dry_run=dry_run,
                )
                print_separator(logger)

            logger.info("Snapshot prune completed.")
            success = True

    except Exception as e:
        error_logger.error(f"Fatal error: {e}")
        raise

    finally:
        # Mail on failure
        if args.send_mail and not success:
            MailTo(
                logger,
                error_logger,
                recipient=args.send_mail,
                log_folder=log_folder,
                prefix=prefix,
                subject="Snapshot run FAILED - logs attached",
                intro="Run failed. See attached logs.",
            )

        # Mail on success only if requested
        elif args.send_mail and success and args.mail_on_success:
            MailTo(
                logger,
                error_logger,
                recipient=args.send_mail,
                log_folder=log_folder,
                prefix=prefix,
                subject="Snapshot run SUCCESS - logs attached",
                intro="Run completed successfully. Logs attached.",
            )

        if success:
            delete_old_files(logger, error_logger, log_folder, prefix, older_than, retain_count, dry_run)

        # Clean up empty .err file
        if os.path.exists(err_filepath) and os.path.getsize(err_filepath) == 0:
            os.remove(err_filepath)


if __name__ == "__main__":
    main()
