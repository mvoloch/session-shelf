import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import originals


@unittest.skipUnless(os.name=='nt','Windows only')
class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.r=originals.Review(self.root)
        self.src=dict(tool='Codex',profile='Default',status='detected',id='local',path=str(self.root))
        self.ctx=self.enterContext(patch('originals.context',return_value=([self.src],7)))
        self.block=self.enterContext(patch('originals.protected',return_value=set()))
        self.enterContext(patch('originals.codex_sidebar.scan',return_value=[
            dict(id=str(i),activity=i,title='item',proof={}) for i in range(25)]))
        self.change=self.enterContext(patch('originals.codex_sidebar.change'))

    def plan(self):
        return self.r.preview(['local'])['token']

    def test_no_implicit_authority(self):
        for indices in ([],[True],[0,0],[-1],[25],list(range(21))):
            with self.assertRaises(ValueError):
                self.r.apply(self.plan(),indices,False)
        with self.assertRaises(ValueError):
            self.r.apply(self.plan(),[0],True)
        token=self.plan()
        with patch('originals.time.monotonic',return_value=float('inf')), self.assertRaises(PermissionError):
            self.r.apply(token,[0],False)
        token=self.plan()
        self.ctx.return_value=([self.src],10)
        with self.assertRaises(PermissionError):
            self.r.apply(token,[0],False)
        self.change.assert_not_called()

    def test_partial_and_restart(self):
        token=self.plan()
        self.change.side_effect=[None,PermissionError()]
        self.assertEqual(self.r.apply(token,[2,1,0],False)['done'],1)
        self.assertEqual(self.change.call_count,2)
        with self.assertRaises(PermissionError):
            self.r.apply(token,[1],False)
        self.change.reset_mock(side_effect=True)
        token=self.plan()
        self.block.return_value={'0'}
        self.assertEqual(self.r.apply(token,[0],False)['done'],0)
        self.change.assert_not_called()
        r=originals.Review(self.root)
        plan=r.preview([],True)
        self.assertEqual([x['ident'] for x in plan['items']],['2'])
        self.assertEqual(r.apply(plan['token'],[0],True)['done'],1)
        self.assertFalse(self.change.call_args.args[2])
        self.assertFalse(r.preview([],True)['items'])

    def test_duplicate_and_recent(self):
        (self.root/'claude-code-sessions').mkdir()
        path=self.root/'a.jsonl'
        path.write_text('{}')
        src=[dict(self.src,tool=t) for t in ('Claude Code','Claude Desktop')]
        guard=originals.LiveGuard(src[1],7)
        entry=(None,dict(cliSessionId='A'),None,None)
        with patch('sources.discover',return_value=(src,[])), patch('claude_sidebar._inventory',return_value=[entry]) as inventory:
            self.assertIn('a',guard)
            old=time.time()-8*86400
            os.utime(path,(old,old))
            self.assertNotIn('a',guard)
            inventory.return_value=[entry,entry]
            self.assertIn('a',guard)
