import unittest, json, tempfile
from pathlib import Path
from routes import Routes
from local_search import safe_title

class Navigation(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.sid="12345678-abcd-1234-1234-123456789abc"
        self.local="local_"+self.sid

    def record(self,owner,**kwargs):
        p=Routes(self.home).roots[owner]/"account"/(self.local+".json")
        p.parent.mkdir(parents=True,exist_ok=True)
        kwargs.setdefault('cwd',str(self.home))
        p.write_text(json.dumps(dict(cliSessionId=self.sid,sessionId=self.local,**kwargs)),encoding="utf8")

    def test_missing_cwd(self):
        self.record("Ultra",cwd=str(self.home/"missing"))
        r=Routes(self.home)
        self.assertIsNone(r.resolve("Claude · Ultra",self.sid))
        self.assertIsNone(r.resolve("T3 · Ultra","import:claudeAgent:"+self.sid))
        with self.assertRaisesRegex(ValueError,"indisponível"):
            r.launch("Claude · Ultra",self.sid)

    def test_missing_checkout(self):
        self.record("Empresa",worktreePath=str(self.home/"gone"))
        self.assertIsNone(Routes(self.home,bridge="example://open/").resolve("Claude · Empresa",self.sid))

    def test_no_cwd(self):
        self.record("Empresa",cwd=None)
        self.assertIsNone(Routes(self.home,bridge="example://open/").resolve("Claude · Empresa",self.sid))

    def test_conflict(self):
        self.record("Ultra")
        self.assertIsNone(Routes(self.home,bridge="example://open/").resolve("Claude · Ultra",self.sid,True))

    def test_correct_owner(self):
        self.record("Ultra")
        self.assertIsNone(Routes(self.home).resolve("Claude · Ultra",self.sid))
        r=Routes(self.home,bridge="example://open/")
        self.assertEqual(r.resolve("Claude · Ultra",self.sid)[1],"example://open/"+self.local)
        self.assertFalse(r.resolve("Claude · Empresa",self.sid))
        self.assertFalse(r.resolve("T3 · Ultra","import:claudeAgent:"+self.sid,True))

    def test_cross_account(self):
        self.record("Ultra")
        self.record("Empresa")
        self.assertFalse(Routes(self.home,bridge="example://open/").resolve("Claude · Empresa",self.sid))

    def test_scheduled_not_live(self):
        self.record("Empresa",scheduledTaskId="task")
        self.assertFalse(Routes(self.home,bridge="example://open/").resolve("Claude · Empresa",self.sid))

    def test_codex(self):
        r=Routes(self.home)
        self.assertEqual(r.resolve("T3 · Codex","import:codex:"+self.sid),("Codex","codex://threads/"+self.sid))
        self.assertFalse(r.resolve("Codex",self.sid+"?other=x"))
        self.assertFalse(r.resolve("Antigravity",self.sid))

    def test_title(self):
        self.assertFalse(safe_title("Segue o token abcdefghijklmnop"))
        self.assertFalse(safe_title("Leia https://example.com/"))
        self.assertEqual(safe_title("Revisar orçamento mensal. Depois verificar."),"Revisar orçamento mensal.")
