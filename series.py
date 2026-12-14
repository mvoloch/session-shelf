"""Preview repeated scheduled sessions locally. No model calls or database writes."""
from pathlib import Path
from collections import defaultdict
import time, json, argparse

def preview(records, now_ms):
    series=defaultdict(list)
    for account, path, meta in records:
        task=meta.get("scheduledTaskId")
        if not task or not isinstance(task,str) or meta.get("isArchived") is not False:
            continue
        date=meta.get("lastActivityAt")
        if not isinstance(date,int) or date<=0:
            continue
        series[(account,task)].append((date,path,meta))
    for (account,task),items in series.items():
        newest=max(item[0] for item in items)
        for date,path,meta in items:
            activity = [meta.get(k) for k in ("lastFocusedAt","createdAt","latestUserFrameAt","lastTurnEdgeAt") if meta.get(k) is not None]
            if any(not isinstance(t,int) or t<=0 for t in activity):
                continue
            if date==newest or max([date]+activity)>=now_ms-7*86400000:
                continue
            if any(meta.get(k) for k in ("worktreePath","worktreeName","interruptedAwaitingPerson","isStarred","isPinned","pinCopyId","personWroteAfterStart","scheduledRunContinued","pendingFirstStart","isRunning","isActive")):
                continue
            if not meta.get("cliSessionId"):
                continue
            yield account,path,meta

def files(root):
    for path in root.rglob("local_*.json"):
        if path.is_symlink() or path.resolve()!=path.absolute():
            continue
        meta=json.loads(path.read_text("utf-8-sig"))
        yield str(path.parent),path,meta

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    args=ap.parse_args()
    hits=list(preview(files(args.folder),int(time.time()*1000)))
    print(len(hits),"older scheduled runs. Preview only.")
    for _,p,m in hits:
        print(p.name,m.get("title","")[:100])
