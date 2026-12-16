from datetime import datetime
import unittest
from unittest.mock import patch

import background
import cleanup
import daily
import scheduler
import test_daily


class BackgroundTest(unittest.TestCase):
    setUp = test_daily.DailyTest.setUp
    make = test_daily.DailyTest.make
    load = test_daily.DailyTest.load
    save = test_daily.DailyTest.save

    def schedule(self):
        return self.enterContext(patch('scheduler.manage',
            return_value={'state':'installed', 'enabled':True}))

    def test_runs_closed_then_foreground_does_not_repeat(self):
        task = self.schedule()
        self.assertEqual(self.save(hour=0)['hour'], 0)
        task.assert_called_once_with('install', care=True, apply=True)
        self.load()
        self.assertTrue(self.old.exists())
        self.jobs.set(paused=True)
        self.assertEqual(background.run(), 0)
        self.assertTrue(self.old.exists())
        self.jobs.set(paused=False)
        self.assertEqual(background.run(), 0)
        self.assertFalse(self.old.exists())
        self.make(2)
        self.assertEqual(background.run(), 0)
        self.state = self.load()
        self.assertTrue((self.folder/'main2.log').exists())
        week = self.state['daily']['week']
        self.assertEqual((week['files'],week['raw']),(1,len(b'example')))
        self.assertEqual(week['packed'],sum(z.stat().st_size for z in
                         (self.w.care/'quarantine').glob('*.zip')))
        self.save('off')
        task.assert_called_with('remove',care=True,apply=True)
        self.assertFalse(background.due(daily.read(self.w),datetime.now()))

    def test_hour_and_owner(self):
        self.schedule()
        self.save(hour=13)
        plan = daily.read(self.w)
        self.assertFalse(background.due(plan, datetime(2026,1,1,12,59)))
        self.assertTrue(background.due(plan, datetime(2026,1,1,13)))
        self.assertFalse(background.due(dict(plan,owner='other'),datetime(2026,1,1,15)))

    def test_scope_failure_never_reads_conversations_or_cleans(self):
        self.schedule()
        self.save(hour=0)
        plan = dict(daily.read(self.w), scope='changed', ids=['x'])
        cleanup.write_json(self.w.base/'daily-care/plan.json',plan)
        with patch('connectors.trusted',side_effect=PermissionError), patch('connectors.Library.load') as load, patch('background.notify') as notify:
            for _ in range(2):
                self.assertEqual(background.run(),2)
            notify.assert_called_once()
            load.assert_not_called()
        self.assertTrue(self.old.exists())
        self.assertTrue(self.load()['daily']['alert'])

    def test_registration_refused(self):
        self.schedule().side_effect = PermissionError
        args = dict(version=self.w.version, revision=None, hour=9,
                    mode='save',chats=False,group=self.group)
        self.assertFalse(self.w.call('daily',args)['ok'])
        self.assertEqual(daily.read(self.w),{})
        self.assertTrue(self.old.exists())

    def test_frozen_task_uses_distinct_command(self):
        with patch.object(scheduler.sys,'frozen',True,create=True), patch('scheduler._native',return_value={'state':'installed'}) as call:
            scheduler.manage('install',care=True,apply=True)
            request = call.call_args.args[0]
            self.assertTrue(request['care'])
            self.assertEqual(request['installation'],scheduler.care_id())
            self.assertEqual(request['arguments'],'--daily-care')
            self.assertIn('InteractiveToken',request['xml'])
            self.assertIn('LeastPrivilege',request['xml'])
