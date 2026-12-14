import unittest
from series import preview

class SeriesTests(unittest.TestCase):
    def test_accounts_recency_manual(self):
        def row(account,date,**kw):
            d=dict(lastActivityAt=date,scheduledTaskId="repeat",isArchived=False,cliSessionId=str(date))
            d.update(kw)
            return account,date,d
        runs=[row("A",1),row("B",2),row("A",3,isStarred=True),
              row("A",4,scheduledRunContinued=True),row("A",5,personWroteAfterStart=True),
              row("A",6,scheduledTaskId=None),row("A",7),row("A",8,isArchived=True)]
        self.assertEqual(list(preview(runs,800000000)),[runs[0]])
        self.assertEqual(list(preview(runs,100)),[])

    def test_full_week_per_session(self):
        now = 1800000000000
        def run(n, **extra):
            return "A", n, dict(lastActivityAt=now-n, scheduledTaskId="repeat",
                                isArchived=False, cliSessionId=str(n), **extra)
        rows = [run(1), run(86399999), run(604800000), run(604800001),
                run(704800000,lastFocusedAt=now-1),run(804800000,worktreePath="active")]
        self.assertEqual(list(preview(rows, now)), [rows[3]])
