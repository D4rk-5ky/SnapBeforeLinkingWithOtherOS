"""Run with python -m unittest discover -s tests -v. Never operate on real ZFS."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'SnapBeforeLinkingWithOtherOS.py'
spec = importlib.util.spec_from_file_location('snapshot_app', SOURCE)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class BuildCompatibilityTests(unittest.TestCase):
    def test_source_application_path(self):
        with patch.object(sys, 'frozen', False, create=True):
            self.assertEqual(app.application_path(), str(SOURCE))

    def test_frozen_path_and_log_prefix(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'executable', '/opt/example/SnapBeforeLinkingWithOtherOS'):
            self.assertEqual(app.application_path(), '/opt/example/SnapBeforeLinkingWithOtherOS')
            self.assertEqual(app.script_base_name(), 'SnapBeforeLinkingWithOtherOS')

    def test_source_inherits_environment(self):
        with patch.object(sys, 'frozen', False, create=True):
            self.assertIsNone(app.system_command_env())

    def test_frozen_restores_library_path_without_changing_parent(self):
        values = {'LD_LIBRARY_PATH': '/tmp/example-bundle', 'LD_LIBRARY_PATH_ORIG': '/opt/example/lib', 'PATH': '/usr/bin'}
        with patch.dict(os.environ, values, clear=True), patch.object(sys, 'frozen', True, create=True):
            child = app.system_command_env()
            self.assertEqual(child['LD_LIBRARY_PATH'], '/opt/example/lib')
            self.assertNotIn('LD_LIBRARY_PATH_ORIG', child)
            self.assertEqual(dict(os.environ), values)

    def test_frozen_removes_injected_library_path(self):
        with patch.dict(os.environ, {'LD_LIBRARY_PATH': '/tmp/example-bundle'}, clear=True), patch.object(sys, 'frozen', True, create=True):
            self.assertNotIn('LD_LIBRARY_PATH', app.system_command_env())

    def test_zfs_uses_sanitized_child_environment(self):
        with patch.object(app, 'system_command_env', return_value={'PATH': '/usr/bin'}), patch.object(app.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
            app.run_cmd(['zfs', 'list'])
            self.assertEqual(run.call_args.kwargs['env'], {'PATH': '/usr/bin'})

    def test_mail_uses_sanitized_child_environment(self):
        proc = Mock(returncode=0)
        proc.communicate.return_value = (None, b'')
        with patch.object(app, 'system_command_env', return_value={'PATH': '/usr/bin'}), patch.object(app.subprocess, 'Popen', return_value=proc) as popen:
            self.assertEqual(app.send_mail('Example', 'Example', 'user@example.com'), (0, ''))
            self.assertEqual(popen.call_args.kwargs['env'], {'PATH': '/usr/bin'})

    def test_help_and_version_exit_before_side_effects(self):
        for option in ('--help', '--version'):
            with self.subTest(option=option), patch.object(sys, 'argv', [str(SOURCE), option]), patch.object(app, 'pick_log_folder', side_effect=AssertionError('logs created')), patch.object(app, 'run_cmd', side_effect=AssertionError('external command')):
                with self.assertRaises(SystemExit) as result:
                    app.main()
                self.assertEqual(result.exception.code, 0)

    def test_nonroot_guard_keeps_frozen_logs_outside_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = str(Path(directory) / 'SnapBeforeLinkingWithOtherOS')
            with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'executable', executable), patch.object(sys, 'argv', [executable, '-c', 'create', '-d', 'unused', '-n', 'Example']), patch.object(os, 'geteuid', return_value=1000), patch.object(app, 'run_cmd', side_effect=AssertionError('external command')):
                with self.assertRaises(SystemExit) as result:
                    app.main()
                self.assertEqual(result.exception.code, 1)
            self.assertTrue(list((Path(directory) / 'logs').glob('*.err')))
            # Release logger handles before temporary-directory cleanup.
            for name in ('SnapBeforeLinkingWithOtherOS', 'SnapBeforeLinkingWithOtherOSError'):
                logger = app.logging.getLogger(name)
                for handler in logger.handlers[:]:
                    handler.close()
                    logger.removeHandler(handler)


class SnapshotSafetyTests(unittest.TestCase):
    def test_dry_run_and_retention_only_target_expected_snapshots(self):
        dataset = 'tank/example-data with spaces'
        old = dataset + '@Example_run_2020-01-01_00_00_00'
        newest = dataset + '@Example_run_2020-01-02_00_00_00'
        unrelated = 'tank/other@Example_run_2020-01-01_00_00_00'
        other_name = dataset + '@Other_run_2020-01-01_00_00_00'
        malformed = dataset + '@Example_run_2020-99-99_00_00_00'
        result = subprocess.CompletedProcess([], 0, '\n'.join((old, newest, unrelated, other_name, malformed)), '')
        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run), patch.object(app, 'run_cmd', return_value=result) as run:
                app.delete_named_snapshots(Mock(), Mock(), dataset, 'Example', None, 1, dry_run)
                self.assertEqual(run.call_args_list[0].args[0][-1], dataset)
                destroys = [c.args[0] for c in run.call_args_list if c.args[0][:2] == ['zfs', 'destroy']]
                self.assertEqual(destroys, [] if dry_run else [['zfs', 'destroy', old]])

    def test_create_preserves_spaces_in_dataset_argument(self):
        with patch.object(app, 'snapshot_timestamp_now', return_value='2020-01-01_00_00_00'), patch.object(app, 'run_cmd') as run:
            app.create_named_snapshot(Mock(), Mock(), 'tank/example-data with spaces', 'Example', 'run')
            self.assertEqual(run.call_args.args[0], ['zfs', 'snapshot', 'tank/example-data with spaces@Example_run_2020-01-01_00_00_00'])


if __name__ == '__main__':
    unittest.main()
