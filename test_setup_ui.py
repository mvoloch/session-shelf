from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import discovery
import jobs
import scheduler
import setup_ui
from test_discovery import report
from workspace import Workspace


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path,'home',return_value=self.base))
        self.enterContext(patch.object(discovery,'STATE',self.base/'discovery'))
        self.enterContext(patch.object(jobs,'ROOT',self.base/'jobs'))
        self.enterContext(patch.object(discovery,'device',return_value=report()['device']))
        discovery.save_report(report(),discovery.STATE)
        self.workspace=Workspace()
        self.workspace.records[0]['last_activity']=time.time()-10*86400
        self.workspace._state()
        self.choices={'a'*32:dict(captured=100,sources=['source'],volumes=[])}
        self.pref=dict(indexText=False,automation=['assess'],interval='daily',hour=9,retentionDays=30,
                       coordinator='local',backupDestinations=[],projectRoot='')
        self.call('load')

    def call(self,action,**params):
        return self.workspace._dispatch('setup-'+action,dict(version=self.workspace.version,**params))

    def test_only_native_picks_and_explicit_category_action(self):
        path=self.base/'projects'
        path.mkdir()
        self.pref['projectRoot']=str(path)
        with self.assertRaises(ValueError):
            self.call('save',choices=self.choices,preferences=self.pref)
        with patch.object(self.workspace,'choose',return_value=[path]):
            self.call('folder')
        self.call('save',choices=self.choices,preferences=self.pref)
        self.assertFalse(list(path.iterdir()))
        self.call('projects')
        self.assertTrue((path/'Work').is_dir())
        self.assertFalse(jobs.ROOT.exists())

    def test_inactivity_threshold_and_reset(self):
        self.assertIn(0,self.workspace._state()['batch']['archive'])
        self.call('save',choices=self.choices,preferences=self.pref)
        self.assertNotIn(0,self.workspace._state()['batch']['archive'])
        self.call('reset')
        self.assertIn(0,self.workspace._state()['batch']['archive'])

    def test_activation_is_separate(self):
        journal=jobs.Jobs(jobs.ROOT)
        with patch.object(scheduler,'manage',return_value=dict(state='installed',enabled=True)) as manage, \
             patch.object(jobs,'Jobs',return_value=journal):
            with self.assertRaises(ValueError):
                self.call('enable',hour=9)
            self.call('save',choices=self.choices,preferences=self.pref)
            manage.assert_not_called()
            self.call('enable',hour=12)
            manage.assert_called_once_with('install',apply=True)
            self.assertEqual(journal.settings()['hour'],12)
            self.call('disable')
            self.assertFalse(journal.settings()['enabled'])

    def test_packaged_task_needs_no_python(self):
        with patch.object(scheduler.sys,'frozen',True,create=True), \
             patch.object(scheduler.sys,'platform','win32'), \
             patch.object(scheduler,'_native',return_value={'state':'absent'}) as native:
            scheduler.manage('install')
            self.assertEqual(native.call_args.args[0]['arguments'],'--tick')
