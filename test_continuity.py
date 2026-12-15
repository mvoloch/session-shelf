import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import projects
import workspace


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path,'home',return_value=self.root))
        self.w=workspace.Workspace()
        self.w.root=self.root/'projects'
        for category in projects.CATEGORIES:
            (self.w.root/category).mkdir(parents=True)
        project=self.w.root/'Lab'/'atlas'
        project.mkdir()
        self.w.records=[dict(title='Test decision',project='src',source='Codex',id='test',
                             date='',workspacePath=str(project/'src'),last='sensitive text')]

    def test_folder_hint_and_override(self):
        result=self.w._state()
        self.assertEqual(result['rows'][0]['suggestion'],'atlas')
        self.assertNotIn('workspacePath',result['rows'][0])
        result=self.w._dispatch('edit',dict(version=self.w.version,uid=0,field='project',value='src'))
        self.assertEqual(result['rows'][0]['project'],'src')
        self.assertFalse(result['batch']['suggestions'])

    def test_explicit_note_only(self):
        self.w._state()
        args=dict(version=self.w.version,uid=0,summary='Decided',step='Next')
        note=self.w._dispatch('handoff',args)
        self.assertNotIn('Test decision',note)
        self.assertNotIn('sensitive text',note)
        self.assertIn('Test decision',self.w._dispatch('handoff',dict(args,labels=True)))
        self.assertFalse(self.w.call('handoff',dict(args,summary='sk-'+'a'*24))['ok'])
        self.w._state()
        self.assertFalse(self.w.call('handoff',args)['ok'])
