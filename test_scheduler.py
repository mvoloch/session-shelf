"""Scheduler tests with simulated native calls. No task registration."""
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import scheduler

_NS = {'t': 'http://schemas.microsoft.com/windows/2004/02/mit/task'}


class SchedulerTests(unittest.TestCase):
    def test_install_preview_builds_hourly_interactive_task(self):
        result = {'name': 'test-task', 'state': 'absent', 'changed': False}
        with (patch.object(scheduler.sys, 'platform', 'win32'),
              patch.object(Path, 'is_file', return_value=True),
              patch.object(scheduler, '_native', return_value=result) as native):
            preview = scheduler.manage('install')
        self.assertTrue(preview['preview'])
        self.assertFalse(preview['changed'])
        request = native.call_args.args[0]
        self.assertFalse(request['apply'])
        xml = ET.fromstring(request['xml'])
        expected = {
            'Triggers/TimeTrigger/Repetition/Interval': 'PT1H',
            'Principals/Principal/LogonType': 'InteractiveToken',
            'Principals/Principal/RunLevel': 'LeastPrivilege',
            'Settings/StartWhenAvailable': 'true',
            'Settings/MultipleInstancesPolicy': 'IgnoreNew',
            'Settings/Hidden': 'true',
            'Actions/Exec/Command': request['pythonw'],
            'Actions/Exec/Arguments': request['arguments'],
            'Actions/Exec/WorkingDirectory': request['directory'],
        }
        for key, value in expected.items():
            self.assertEqual(xml.findtext('/'.join(f't:{part}' for part in key.split('/')),
                                          namespaces=_NS), value)
        self.assertIsNotNone(xml.find('t:Triggers/t:LogonTrigger/t:UserId', namespaces=_NS))
        self.assertTrue(request['arguments'].startswith('-B '))
        self.assertTrue(request['arguments'].endswith(' tick'))
        self.assertEqual(Path(request['pythonw']).name, 'pythonw.exe')

    def test_explicit_install_and_remove_share_stable_installation_id(self):
        with (patch.object(scheduler.sys, 'platform', 'win32'),
              patch.object(Path, 'is_file', return_value=True),
              patch.object(scheduler, '_native', side_effect=[
                  {'state': 'installed', 'changed': True},
                  {'state': 'absent', 'changed': True},
              ]) as native):
            installed = scheduler.manage('install', apply=True)
            removed = scheduler.manage('remove', apply=True)
        self.assertTrue(installed['changed'])
        self.assertTrue(removed['changed'])
        install, remove = [call.args[0] for call in native.call_args_list]
        self.assertEqual(install['installation'], remove['installation'])
        self.assertTrue(install['apply'])
        self.assertTrue(remove['apply'])

    def test_remove_defaults_to_observation_and_conflict_is_fail_closed(self):
        with (patch.object(scheduler.sys, 'platform', 'win32'),
              patch.object(scheduler, '_native', side_effect=[
                  {'state': 'conflict', 'changed': False},
                  {'state': 'conflict', 'changed': False},
              ]) as native):
            preview = scheduler.manage('remove')
            with self.assertRaisesRegex(RuntimeError, 'does not belong'):
                scheduler.manage('remove', apply=True)
        self.assertTrue(preview['preview'])
        self.assertFalse(native.call_args_list[0].args[0]['apply'])
        self.assertEqual(preview['state'], 'conflict')

    def test_unsupported_platform_and_status_apply_reject_before_native_call(self):
        with (patch.object(scheduler.sys, 'platform', 'linux'),
              patch.object(scheduler, '_native') as native):
            with self.assertRaisesRegex(RuntimeError, 'requires Windows'):
                scheduler.manage('status')
        native.assert_not_called()
        with (patch.object(scheduler.sys, 'platform', 'win32'),
              patch.object(scheduler, '_native') as native):
            with self.assertRaises(ValueError):
                scheduler.manage('status', apply=True)
        native.assert_not_called()

    def test_native_invocation_passes_paths_as_data_without_shell(self):
        request = {'directory': 'C:/Some folder/$word & space', 'apply': False}
        with (patch.dict(scheduler.os.environ, {'SystemRoot': 'C:/Windows'}),
              patch.object(scheduler.subprocess, 'CREATE_NO_WINDOW', 0x08000000, create=True),
              patch.object(scheduler.subprocess, 'run', return_value=subprocess.CompletedProcess(
                  [], 0, '{"state":"absent","changed":false}', '')) as process):
            result = scheduler._native(request)
        command, = process.call_args.args
        options = process.call_args.kwargs
        self.assertIn('-NonInteractive', command)
        self.assertIn('-EncodedCommand', command)
        self.assertNotIn(request['directory'], ' '.join(command))
        self.assertEqual(json.loads(options['env'][scheduler._REQUEST]), request)
        self.assertFalse(options.get('shell', False))
        self.assertEqual(result['state'], 'absent')


if __name__ == '__main__':
    unittest.main()
