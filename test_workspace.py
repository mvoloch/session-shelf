import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from shell_app import page
from workspace import Workspace, catalog

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.service = Workspace()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.service.growth = self.root / 'growth'
        self.service.care = self.root / 'care'
        self.state = self.service._dispatch('load', {})

    def request(self, action, **args):
        return self.service.call(action, dict(version=self.state['version'], **args))

    def test_stale_edits(self):
        out = self.request('edit', uid=0, field='star', value=True)
        self.assertTrue(out['value']['rows'][0]['star'])
        self.assertFalse(self.request('edit', uid=0, field='star', value=False)['ok'])

    def test_invalid_requests(self):
        self.assertFalse(self.request('read', uid=-1)['ok'])
        self.assertFalse(self.request('cleanup', op='daily')['ok'])
        self.assertFalse(self.request('launch', uid=0)['ok'])
        self.assertFalse(self.request('edit', uid=0, field='source', value='Other')['ok'])

    def test_import_ignores_unsafe_attributes(self):
        file = self.root / 'sample.jsonl'
        file.write_text('{"date":"","source":"Demo","id":"i","title":"<b>test</b>","project":"A","launch":true,"running":true}')
        data = catalog(file)[0]
        self.assertNotIn('launch', data)
        self.assertNotIn('running', data)

    def test_new_folder(self):
        with patch.object(self.service, 'choose', return_value=[self.root]):
            self.state = self.request('root')['value']
        self.assertTrue(self.request('project',category='Personal',name='garden')['ok'])
        self.assertIn('## Goal',(self.root/'Personal/garden/README.md').read_text())

    def test_related(self):
        result = self.request('related', uid=0)['value']
        self.assertIn([7, 'Linked session'], result)

    def test_page(self):
        html = page()
        self.assertIn('lang="en"',html)
        self.assertIn('pywebviewready',html)
        self.assertNotIn('/*SCRIPT*/',html)
        self.assertNotIn('<script src=',html)
