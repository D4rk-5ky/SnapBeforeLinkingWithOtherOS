#!/usr/bin/python3
import os
import re
import datetime
import logging
import subprocess
import argparse
import glob
from typing import List, Tuple, Optional

class CustomLogger(logging.Logger):
    def __init__(self, name, log_filename):
        super().__init__(name)

        # Set up formatter for log messages
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

        # Set up log file handler
        file_handler = logging.FileHandler(log_filename)
        file_handler.setLevel(logging.DEBUG)  # or INFO as desired
        file_handler.setFormatter(formatter)
        self.addHandler(file_handler)

        # Set up console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.addHandler(console_handler)
        
def setup_logger(log_folder: str, log_date: str) -> Tuple[logging.Logger, logging.Logger, str]:
    """
    Creates two loggers:
      - main logger: INFO to console, DEBUG to .log
      - error logger: ERROR to console and ERROR to .err

    Returns: (logger, error_logger, err_filepath)
    """
    os.makedirs(log_folder, exist_ok=True)

    log_filepath = os.path.join(log_folder, f"SnapBeforeWatchTower-Date-{log_date}.log")
    err_filepath = os.path.join(log_folder, f"SnapBeforeWatchTower-Date-{log_date}.err")

    fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    def _build_logger(name: str, level: int, handlers: List[logging.Handler]) -> logging.Logger:
        lg = logging.getLogger(name)
        lg.setLevel(level)
        lg.propagate = False  # do not double-log via root logger

        # Prevent duplicate handlers if the script is run multiple times in-process
        if lg.handlers:
            # If you *really* want to rebuild handlers each time, clear:
            lg.handlers.clear()

        for h in handlers:
            h.setFormatter(fmt)
            lg.addHandler(h)

        return lg

    # Main logger handlers
    file_h = logging.FileHandler(log_filepath)
    file_h.setLevel(logging.DEBUG)

    console_h = logging.StreamHandler()
    console_h.setLevel(logging.INFO)

    logger = _build_logger(
        name="SnapBeforeWatchTower",
        level=logging.DEBUG,
        handlers=[file_h, console_h],
    )

    # Error logger handlers (err file + console)
    err_file_h = logging.FileHandler(err_filepath)
    err_file_h.setLevel(logging.ERROR)

    err_console_h = logging.StreamHandler()
    err_console_h.setLevel(logging.ERROR)

    error_logger = _build_logger(
        name="SnapBeforeWatchTowerError",
        level=logging.ERROR,
        handlers=[err_file_h, err_console_h],
    )

    return logger, error_logger, err_filepath


def _run_cmd(cmd: List[str]) -> subprocess.CompletedProcess:
    """
    Helper: run a command and capture stdout/stderr as text.
    """
    return subprocess.run(cmd, capture_output=True, text=True)

def get_newest_files(log_dir, prefix):
    files = glob.glob(os.path.join(log_dir, f"{prefix}*"))
    # Use modification time (mtime) which is more portable than creation time
    files.sort(key=os.path.getmtime, reverse=True)
    
    newest_log = None
    newest_err = None

    for file in files:
        ext = os.path.splitext(file)[-1][1:]  # Get the file extension without the dot
        if ext == "log" and not newest_log:
            newest_log = file
        elif ext == "err" and not newest_err:
            newest_err = file
        
        if newest_log and newest_err:
            break

    return newest_log, newest_err

# This is is for the send mail part
def send_mail(subject, body, recipient, attachment_files=None):
    mail_command = ['mail', '-s', subject, recipient]

    if attachment_files:
        for file in attachment_files:
            mail_command.extend(['--attach', file])
    print("Mail command : ", mail_command)
    process = subprocess.Popen(mail_command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr_output = process.communicate(input=body.encode())

    mail_exit_code = process.returncode

    return mail_exit_code, stderr_output.decode().strip()

# This is for the send mail function
# In case one needs to be notified of errors
#
# FIx and make sure to make it possible to send error message even if .out file is not created yet
def MailTo(logger, error_logger, recipient):
    log_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    
    print_separator(logger)

    logger.info('There is an option to send a mail')

    # Define subject
    subject = "Error snapshotting or cleaning up snapshots/logs - attaching logs"

    # Get the latest .log and .err files
    newest_log, newest_err = get_newest_files(log_folder, "SnapBeforeWatchTower")
    attachment_files = []
    
    # Start by creating an empty body
    body = ""
    
    # Add the latest .log and .err files to the attachment list
    if newest_log:
        attachment_files.append(newest_log)
    if newest_err:
        attachment_files.append(newest_err)

    # Read contents of .err file if present
    if newest_err and os.path.isfile(newest_err):
        with open(newest_err, 'r') as err_file:
            err_contents = err_file.read()
            body += "----------\n\n.err file\n" + err_contents

    # Read contents of .log file if present
    if newest_log and os.path.isfile(newest_log):
        with open(newest_log, 'r') as log_file:
            log_contents = log_file.read()
            body += "----------\n\n.log file\n" + log_contents

    # Send the Mail
    mail_exit_code, stderr_output = send_mail(subject, body, recipient, attachment_files)
                
    if mail_exit_code == 0:
        WasMailSent(logger, error_logger, 0, "")
    else:
        WasMailSent(logger, error_logger, mail_exit_code, stderr_output)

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

def parse_older_than(value):
    pattern = r'^(\d+)([dwm])$'
    match = re.match(pattern, value)
    if not match:
        raise argparse.ArgumentTypeError("Invalid value for --older-than. Use format 'Nd', 'Nw', or 'Nm' (N=integer).")

    num = int(match.group(1))
    unit = match.group(2)

    if unit == 'd':
        return datetime.timedelta(days=num)
    elif unit == 'w':
        return datetime.timedelta(weeks=num)
    elif unit == 'm':
        return datetime.timedelta(days=num * 30)  # Calculate based on 30 days per month
    else:
        raise argparse.ArgumentTypeError("Invalid value for --older-than. Use format 'Nd', 'Nw', or 'Nm' (N=integer).")

def create_snapshot(logger, error_logger, dataset):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H_%M_%S")
    snapshot_name = f"SnapBeforeWatchTower-Date-{timestamp}"
    full_snapshot_name = f"{dataset}@{snapshot_name}"
    logger.info(f"Creating snapshot of: {dataset}")
    logger.debug(f"Full snapshot name: {full_snapshot_name}")

    try:
        subprocess.run(["zfs", "snapshot", full_snapshot_name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, check=True)
    except subprocess.CalledProcessError as e:
        print_separator(logger, error_logger)
        error_logger.error(f"Error creating snapshot of {dataset}. Command output: {e.stderr.strip()}")
        raise e

def extract_snapshot_date(snapshot_name):
    # Assuming the snapshot name has the format 'SnapBeforeWatchTower-Date2023-05-28_09_33_17'
    date_str = snapshot_name.split('Date', 1)[-1]
    return datetime.datetime.strptime(date_str, "%Y-%m-%d_%H_%M_%S")

def is_older_than(logger, error_logger, snapshot_date_str, older_than):
    try:
        snapshot_date = datetime.datetime.strptime(snapshot_date_str, "%Y-%m-%d_%H_%M_%S")
        return datetime.datetime.now() - snapshot_date > older_than
    except ValueError as e:
        error_logger.error(f"Date conversion error: {str(e)}")
        return False  # Assume not older to prevent accidental deletion

   
def delete_old_snapshots(
    logger: logging.Logger,
    error_logger: logging.Logger,
    dataset: str,
    older_than: datetime.timedelta,
    retain_count: int,
) -> None:
    """
    Correct retention behavior:
      - always keep the newest `retain_count` matching snapshots (by parsed timestamp)
      - for older snapshots beyond that, delete only those older than cutoff

    Snapshot name pattern expected:
      SnapBeforeWatchTower-Date-YYYY-MM-DD_HH_MM_SS
      (also accepts DateYYYY... or Date-YYYY... via regex)
    """
    snap_regex = re.compile(
        r"^(?P<full>.+)@SnapBeforeWatchTower-Date-?(?P<ts>\d{4}-\d{2}-\d{2}_\d{2}_\d{2}_\d{2})$"
    )

    # List snapshots (non-recursive, matching your current behavior)
    # If you want recursive, change to: ["zfs","list","-H","-t","snapshot","-o","name","-r",dataset]
    proc = _run_cmd(["zfs", "list", "-H", "-t", "snapshot", "-o", "name", dataset])
    if proc.returncode != 0:
        error_logger.error(f"Error listing snapshots for {dataset}: {proc.stderr.strip()}")
        return

    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return

    snaps = []
    for s in lines:
        m = snap_regex.match(s)
        if not m:
            continue
        ts_str = m.group("ts")
        try:
            ts = datetime.datetime.strptime(ts_str, "%Y-%m-%d_%H_%M_%S")
        except ValueError as e:
            error_logger.error(f"Skipping snapshot with unparseable timestamp: {s} ({e})")
            continue
        snaps.append((ts, s))

    if not snaps:
        return

    # Newest first
    snaps.sort(key=lambda x: x[0], reverse=True)

    # Always keep newest retain_count
    keep_set = set(s for _, s in snaps[:max(retain_count, 0)])

    cutoff = datetime.datetime.now() - older_than

    # Only delete snapshots not in keep_set AND older than cutoff
    to_delete = [s for ts, s in snaps if (s not in keep_set and ts < cutoff)]

    for snap_name in to_delete:
        dproc = _run_cmd(["zfs", "destroy", snap_name])
        if dproc.returncode == 0:
            logger.info(f"Deleted snapshot: {snap_name}")
        else:
            error_logger.error(f"Error deleting snapshot {snap_name}: {dproc.stderr.strip()}")


def delete_old_files(
    logger: logging.Logger,
    error_logger: logging.Logger,
    log_folder: str,
    older_than: datetime.timedelta,
    retain_count: int,
) -> None:
    """
    Deletes old log groups (.log/.err/.digest) based on embedded timestamp, while keeping
    at least `retain_count` newest timestamp groups overall.

    Fixes the edge case where `eligible_for_deletion[:-0]` would become empty.
    """
    os.makedirs(log_folder, exist_ok=True)

    # Matches:
    #   SnapBeforeWatchTower-Date-YYYY-MM-DD_HH_MM_SS.log|err|digest
    # and some minor variations you already support
    date_pattern = re.compile(
        r"SnapBeforeWatchTower[-_][Dd]ate[-_]?(?P<ts>\d{4}-\d{2}-\d{2}_\d{2}_\d{2}_\d{2})\.(?P<ext>log|err|digest)$"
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

    # Oldest -> newest
    all_dates = sorted(files_by_ts.keys())

    cutoff = datetime.datetime.now() - older_than
    eligible = [d for d in all_dates if d < cutoff]

    # Ensure we keep at least `retain_count` newest groups overall
    keep_needed = max(retain_count, 0)
    currently_kept = len(all_dates) - len(eligible)

    if currently_kept < keep_needed:
        # We must retain some of the newest dates from the eligible list
        to_retain = keep_needed - currently_kept
        if to_retain > 0:
            eligible = eligible[:-to_retain]  # keep newest `to_retain` among eligible

    # Delete all files for the remaining eligible date groups
    for d in eligible:
        for filename in files_by_ts.get(d, []):
            path_to_file = os.path.join(log_folder, filename)
            try:
                os.remove(path_to_file)
                logger.info(f"Deleted file: {filename}")
            except Exception as e:
                error_logger.error(f"Failed to delete file: {filename}. Error: {e}")

def print_separator(logger, error_logger=None):
    separator_length = 20
    separator = "\n" + "\n" + "-" * separator_length + "\n"
    
    if error_logger:
        error_logger.error(separator)
    else:
        logger.info(separator)
        
def save_docker_image_digests():
    log_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    os.makedirs(log_folder, exist_ok=True)
    filename = f"SnapBeforeWatchTower-Date-{datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')}.digest"
    filepath = os.path.join(log_folder, filename)
    with open(filepath, "w") as file:
        subprocess.run(["docker", "images", "--digests"], stdout=file)

def main():
    global err_filepath  # Use the global variable
    parser = argparse.ArgumentParser(description='Create or delete snapshots for ZFS datasets.')
    parser.add_argument('-c', '--command', choices=['create', 'delete'], required=True, help='Command: create or delete')
    parser.add_argument('-f', '--file', required=True, help='Path to the file containing the dataset names')
    parser.add_argument('--older-than', type=parse_older_than, required=True, help="Delete snapshots older than 'Nd', 'Nw', or 'Nm' (N=integer)")
    parser.add_argument('--retain-count', type=int, required=True, help='Number of snapshots to retain despite being older')
    parser.add_argument('--send-mail', metavar='EMAIL', help='Send an email notification to the specified email address')
    
    args = parser.parse_args()

    log_date = datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')
    log_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    os.makedirs(log_folder, exist_ok=True)

    # Create separate loggers for main logs and error logs
    logger, error_logger, err_filepath = setup_logger(log_folder, log_date)

    with open(args.file, "r") as file:
        datasets = file.read().splitlines()

    try:
        if args.command == 'create':
            save_docker_image_digests()
            print_separator(logger)
            logger.info("Starting snapshot creation...")
            for dataset in datasets:
                print_separator(logger)
                create_snapshot(logger, error_logger, dataset)
                delete_old_snapshots(logger, error_logger, dataset, args.older_than, args.retain_count)
            print_separator(logger)
            logger.info("Snapshot creation completed.")
            delete_old_files(logger, error_logger, log_folder, args.older_than, args.retain_count)

        elif args.command == 'delete':
            print_separator(logger)
            logger.info("Starting snapshot deletion...")
            for dataset in datasets:
                delete_old_snapshots(logger, error_logger, dataset, args.older_than, args.retain_count)
            print_separator(logger)
            logger.info("Snapshot deletion completed.")
            delete_old_files(logger, error_logger, log_folder, args.older_than, args.retain_count)

    except Exception as e:
        print_separator(logger, error_logger)
        error_logger.exception("An error occurred:")
        print_separator(logger, error_logger)
        if args.send_mail:
            MailTo(logger, error_logger, args.send_mail)

    finally:
        # Check if the .err file is empty, and remove it if it is
        if os.path.exists(err_filepath) and os.path.getsize(err_filepath) == 0:
            os.remove(err_filepath)

if __name__ == "__main__":
    main()
