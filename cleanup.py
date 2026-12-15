"""Session Shelf disk care. Windows, standard library, no network or model.
Independent implementation inspired by Walle (see CLEANUP.md).
"""
from pathlib import Path
from collections import Counter
import datetime as dt
import os, sys, time, hashlib, re, json, zipfile, shutil, tempfile, stat, argparse
from contextlib import contextmanager

DAY = 86400
PACKAGE = "AppData/Local/Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache"
RULES = {
    "Codex · logs técnicos": (PACKAGE+"/Local/Codex/Logs", "codex", 7),
    "Claude Empresa · logs rotativos": (".claude-enterprise/logs", "log", 7),
    "Claude Ultra · logs rotativos": ("AppData/Roaming/Claude/logs", "log", 7),
    "T3 · compilação": ("AppData/Local/Temp/t3code/compile-cache", "compile", 7),
    "Claude · temporários": ("AppData/Local/Temp/claude", "pyc", 3),
}
for app, root in [
    ("Claude Ultra", "AppData/Roaming/Claude"),
    ("Claude Ultra · prévia", "AppData/Roaming/Claude/Partitions/launch-preview-cowork-shared"),
    ("Claude Empresa · prévia", ".claude-enterprise/Partitions/launch-preview-cowork-shared"),
    ("Claude Empresa", ".claude-enterprise"),
    ("Codex", PACKAGE+"/Roaming/Codex/web/Codex/Default"),
    ("Antigravity", ".gemini/antigravity-browser-profile/Default"),
    ("Antigravity IDE", "AppData/Roaming/Antigravity"),
    ("T3", "AppData/Roaming/t3code-v2"),
]:
    for folder in ("Cache/Cache_Data", "Code Cache/js", "Code Cache/wasm", "GPUCache", "GrShaderCache"):
        RULES[app+" · "+folder] = (root+"/"+folder, "cache", 7)

# Separate observation-only roots. No worktree, session or Git repository is
# ever eligible, even if a status command would report a clean checkout.
WATCH = {
    "Claude · histórico": ".claude/projects",
    "Claude Empresa · histórico": ".claude-login/projects",
    "Claude · máquina virtual pessoal": "AppData/Roaming/Claude/vm_bundles",
    "Claude · máquina virtual empresa": ".claude-enterprise/vm_bundles",
    "Codex · sessões": ".codex/sessions",
    "Codex · projetos e cópias Git": ".codex/worktrees",
    "Codex · histórico local": ".codex/thread_history_1.sqlite",
    "Codex · cache dos plugins": ".codex/cache",
    "Codex · downloads": PACKAGE+"/primary-download",
    "T3 · dados": ".t3/userdata",
    "T3 · pacotes": ".t3/caches",
    "Antigravity · conversas": ".gemini/antigravity/conversations",
}

def eligible(rel, kind):
    n = rel.name
    if kind == "codex":
        return bool(re.fullmatch(r"\d{4}/\d{2}/\d{2}/codex-desktop-[0-9a-f-]{36}-[\w-]+\.log", rel.as_posix()))
    if kind == "log":
        return len(rel.parts)==1 and bool(re.fullmatch(r"(main|claude\.ai-web)[1-9]\d*\.log", n))
    if kind == "cache":
        return len(rel.parts)==1 and bool(re.fullmatch(r"([0-9a-f]{16}_[01]|f_[0-9a-f]{6})", n))
    if kind == "compile":
        return bool(re.fullmatch(r"[a-f0-9]{8}", n))
    if kind == "pyc":
        return rel.parent.name=="__pycache__" and bool(re.fullmatch(r".+\.cpython-\d+(\.opt-\d+)?\.pyc",n))
    return False

def linked(s):
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s,"st_file_attributes",0) & 0x441400)

def check(p):
    if not p.is_absolute() or ".." in p.parts:
        raise ValueError("Invalid path")
    for a in [*reversed(p.parents),p]:
        try:
            if linked(a.lstat()):
                raise ValueError("Redirected path")
        except FileNotFoundError:
            break

def fingerprint(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink

def source(home, name, relative):
    root, kind, age = RULES[name]
    rel = Path(relative)
    if rel.anchor or ".." in rel.parts or ":" in relative or not eligible(rel, kind):
        raise ValueError("Outside rule")
    p = home/root/rel
    check(p)
    for a in p.parents:
        if os.path.lexists(a/".git"):
            raise ValueError("Git")
        if a == home:
            break
    return p

def scan(home, protected, now, only=None):
    rows, picks = {}, []
    for name, rule in {**RULES, **{k:(v,None,0) for k,v in WATCH.items()}}.items():
        if only is not None and name != only:continue
        sub, kind, age = rule
        root = home/sub
        try:
            check(root)
            root.stat()
        except FileNotFoundError:
            continue
        except (OSError,ValueError):
            rows[name]=dict(total=0,ready=0,errors=1,skip=0)
            continue
        stats = rows[name] = dict(total=0,ready=0,errors=0,skip=0)
        todo = [root]
        while todo:
            p = todo.pop()
            try:
                s = p.lstat()
                if linked(s):
                    stats["skip"]+=1
                    continue
                if stat.S_ISDIR(s.st_mode):
                    if kind and os.path.lexists(p/".git"):
                        stats["skip"]+=1
                        continue
                    todo.extend(p.iterdir())
                    continue
                if not stat.S_ISREG(s.st_mode):
                    continue
                stats["total"]+=s.st_size
                if not kind or name in protected or s.st_nlink!=1 or not 0<s.st_size<=128*1024**2:
                    continue
                if s.st_mtime>now-age*DAY or not eligible(p.relative_to(root),kind):
                    continue
                rel=p.relative_to(root).as_posix()
                source(home,name,rel)
                stats["ready"]+=s.st_size
                picks.append((name,rel,fingerprint(s)))
            except (OSError,ValueError):
                stats["errors"]+=1
    return rows,picks

@contextmanager
def exclusive(p):
    """Keep the same file locked from reading until deletion, or skip it."""
    import ctypes as ct
    from ctypes import wintypes as w
    import msvcrt
    k=ct.WinDLL("kernel32",use_last_error=True)
    create=k.CreateFileW
    create.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    create.restype=w.HANDLE
    h=create(str(p),0x80010000,0,None,3,0x00200000,None)
    if h==w.HANDLE(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
    except BaseException:
        k.CloseHandle(w.HANDLE(h))
        raise
    with os.fdopen(fd,"rb") as f:
        def discard():
            flag=w.BOOL(1)
            if not k.SetFileInformationByHandle(w.HANDLE(h),4,ct.byref(flag),ct.sizeof(flag)):
                raise ct.WinError(ct.get_last_error())
        yield f,discard

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path,value):
    check(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(json.dumps(value,ensure_ascii=False).encode())
    os.replace(f.name,path)

def unpack(home,archive):
    check(archive)
    if not re.fullmatch(r"[0-9a-f]{64}\.zip",archive.name) or archive.stat().st_nlink!=1:
        raise ValueError("Unknown archive")
    with zipfile.ZipFile(archive) as z:
        if z.namelist()!=["meta","data"] or z.getinfo("meta").file_size>16384 or z.getinfo("data").file_size>128*1024**2:
            raise ValueError("Unknown entries")
        meta=z.read("meta")
        if digest(meta)!=archive.stem:
            raise ValueError("Invalid manifest")
        info=json.loads(meta)
        p=source(home,info["name"],info["rel"])
        data=z.read("data")
        if digest(data)!=info["hash"]:
            raise ValueError("Invalid contents")
        return info,p,data

def hold(home,box,pick,now,*,validate=None):
    name,rel,expected=pick
    p=source(home,name,rel)
    check(box)
    with exclusive(p) as (f,discard):
        s=os.fstat(f.fileno())
        if linked(s) or fingerprint(s)!=expected or s.st_nlink!=1 or s.st_mtime>now-DAY*RULES[name][2]:
            raise ValueError("Changed")
        if validate is not None:validate(f,s)
        if RULES[name][1]=="pyc":
            py=p.parent.parent/(p.name.split(".cpython-")[0]+".py")
            check(py)
            if not py.is_file():raise ValueError("No source")
        data=f.read()
        meta=json.dumps(dict(name=name,rel=rel,hash=digest(data),held=now,mtime=s.st_mtime)).encode()
        archive=box/(digest(meta)+".zip")
        with archive.open("xb") as output:
            with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=4) as z:
                z.writestr("meta",meta)
                z.writestr("data",data)
            output.flush()
            os.fsync(output.fileno())
        try:
            if unpack(home,archive)[2]!=data or fingerprint(os.fstat(f.fileno()))!=expected:
                raise ValueError("Verification failed")
            source(home,name,rel)
            discard()
        except Exception:
            archive.unlink()
            raise
    if os.path.lexists(p):
        raise OSError("File still present")
    return len(data),archive.stat().st_size

def restore(home,archive):
    info,p,data=unpack(home,archive)
    p.parent.mkdir(parents=True,exist_ok=True)
    check(p)
    with p.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if digest(p.read_bytes())!=info["hash"]:
        raise ValueError("Restore failed")
    # A fresh timestamp prevents immediate pickup.
    archive.unlink()
    return len(data)

def expire(home,archive,now,protected):
    if archive.lstat().st_mtime>now-7*DAY:
        return 0
    info,_,_=unpack(home,archive)
    if info["name"] in protected or info["held"]>now-7*DAY:
        return 0
    size=archive.stat().st_size
    archive.unlink()
    return size

@contextmanager
def lock(base):
    import msvcrt
    check(base)
    base.mkdir(parents=True,exist_ok=True)
    check(base/"run.lock")
    with (base/"run.lock").open("a+b") as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        yield

def read_json(p,default):
    check(p)
    return json.loads(p.read_bytes()) if p.exists() else default

def run(home,base,action,group=None):
    now=time.time()
    box=base/"quarantine"
    check(box)
    box.mkdir(exist_ok=True)
    prefs=base/"protected.json"
    protected=set(read_json(prefs,[]))
    if group and group not in RULES:
        raise ValueError("Unknown rule")
    if action=="protect":
        if group not in RULES:raise ValueError("Choose rule")
        protected.symmetric_difference_update([group])
        write_json(prefs,sorted(protected))
    stats=Counter()
    history=read_json(base/"history.json",[])
    before=shutil.disk_usage(base).free
    for a in (list(box.glob("*.zip")) if action in ("daily","restore") else []):
        try:
            if action=="daily" and read_json(base/"retention.json",{}).get("expire_after_days")==7:
                stats["expired"]+=expire(home,a,now,protected)
            elif action=="restore":
                info,_,_=unpack(home,a)
                if info["name"]==group:
                    stats["restored"]+=restore(home,a)
                    protected.add(group)
                    write_json(prefs,sorted(protected))
        except FileExistsError:
            stats["conflicts"]+=1
        except (OSError,ValueError,KeyError,zipfile.BadZipFile):
            stats["errors"]+=1
    rows,picks=scan(home,protected,now)
    if action in ("daily","clean"):
        for pick in picks:
            if group and pick[0]!=group:continue
            try:
                raw,stored=hold(home,box,pick,now)
                stats["removed"]+=raw
                stats["packed"]+=stored
                stats["count"]+=1
                rows[pick[0]]["total"]-=raw
                rows[pick[0]]["ready"]-=raw
            except (OSError,ValueError,zipfile.BadZipFile):
                stats["skipped"]+=1
                rows[pick[0]]["skip"]+=1
    for a in box.glob("*.zip"):
        try:
            check(a)
            with zipfile.ZipFile(a) as z:
                if z.getinfo("meta").file_size>16384:raise ValueError()
                name=json.loads(z.read("meta"))["name"]
            rows.setdefault(name,dict(total=0,ready=0,errors=0,skip=0))
            rows[name]["held"]=rows[name].get("held",0)+a.stat().st_size
        except (OSError,ValueError,KeyError,zipfile.BadZipFile):
            stats["errors"]+=1
    stats["errors"]+=sum(r["errors"] for r in rows.values())
    report=dict(time=now,action=action,stats=dict(stats),rows=rows,protected=sorted(protected),
                free=shutil.disk_usage(base).free,initial=before)
    write_json(base/"history.json",history[-179:]+[report])
    return report

def mb(n):
    return f"{n/1e6:,.1f}".replace(","," ").replace(".",",")

def gui(home,base,test=False,parent=None):
    import tkinter as tk
    from tkinter import ttk,messagebox
    import threading,queue
    root=parent if parent is not None else tk.Tk()
    if parent is None:
        root.title("Session Shelf / Cleanup")
        root.geometry("1080x670")
    if test:root.withdraw()
    main=ttk.Frame(root,padding=18)
    main.pack(fill="both",expand=True)
    ttk.Label(main,text="Disk cleanup",font=("Segoe UI",18,"bold")).pack(anchor="w")
    summary=tk.StringVar(value="Scanning local folders…")
    ttk.Label(main,textvariable=summary,padding=(0,8)).pack(anchor="w")
    columns=["Group","Total MB","Change MB","Eligible MB","Held MB","Rule"]
    panel=ttk.Frame(main)
    panel.pack(fill="both",expand=True)
    tree=ttk.Treeview(panel,columns=columns,show="headings",selectmode="browse")
    for i,(k,w) in enumerate(zip(columns,[315,90,105,90,115,210])):
        tree.heading(k,text=k)
        tree.column(k,width=w,anchor="w" if i in (0,5) else "e",stretch=i in (0,5))
    scroll=ttk.Scrollbar(panel,command=tree.yview)
    scroll.pack(side="right",fill="y")
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(fill="both",expand=True)
    detail=tk.StringVar()
    ttk.Label(main,textvariable=detail,wraplength=980,padding=(0,10)).pack(anchor="w")
    foot=ttk.Frame(main)
    foot.pack(fill="x")
    buttons=[]
    events=queue.Queue()
    def select(*_):
        if not tree.selection():return
        k=tree.selection()[0]
        if k in RULES:
            path,kind,days=RULES[k]
            detail.set(str(home/path)+f"\nOnly matching technical files unchanged for {days} days. Protection blocks cleanup and expiration. Restoring protects the group.")
        else:
            detail.set(str(home/WATCH[k])+"\nMeasure only. Project, history or uncertain use.")
    def show():
        hist=read_json(base/"history.json",[])
        if not hist:return
        r=hist[-1]
        old=next((a for a in reversed(hist[:-1]) if a["time"]<=r["time"]-DAY*.95),hist[0])
        prev=old["rows"]
        rows=r["rows"]
        tree.delete(*tree.get_children())
        for k,x in sorted(rows.items(),key=lambda a:(-a[1]["ready"],-a[1]["total"])):
            label="Measure only" if k not in RULES else "Protected" if k in r["protected"] else f"After {RULES[k][2]} days"
            if x["errors"]:label+=" · incompleto"
            if x["skip"]:label+=f" · {x['skip']} ignorados"
            delta=mb(x["total"]-prev[k]["total"]) if k in prev and len(hist)>1 else "—"
            tree.insert("","end",iid=k,values=(k.replace("Empresa","Work").replace("logs técnicos","technical logs").replace("logs rotativos","rotating logs").replace("compilação","build cache").replace("temporários","temporary files").replace("prévia","preview").replace("histórico","history").replace("máquina virtual pessoal","personal virtual machine").replace("máquina virtual empresa","work virtual machine").replace("sessões","sessions").replace("projetos e cópias Git","projects and Git copies").replace("cache dos plugins","plugin cache").replace("dados","data").replace("pacotes","packages").replace("conversas","conversations"),mb(x["total"]),delta,mb(x["ready"]),mb(x.get("held",0)),label))
        when=lambda x:dt.datetime.fromtimestamp(x["time"]).strftime("%d/%m %H:%M")
        last=next((a for a in reversed(hist) if a["action"] in ("daily","clean")),None)
        info="No cleanup recorded."
        if last:
            st=last["stats"]
            net=st.get("removed",0)-st.get("packed",0)+st.get("expired",0)
            info=f"Cleanup on {when(last)} · logical balance {mb(net)} MB · {st.get('count',0)} items · {st.get('skipped',0)} skipped."
        summary.set(f"{when(r)}   ·   {r['free']/1e9:.1f} GB free   ·   {mb(sum(x['ready'] for x in rows.values()))} MB eligible   ·   Change since {when(old)}   ·   {r['stats'].get('errors',0)} errors\n"+info)
        detail.set("Select a group to see its folder. Held shows compressed quarantine size. Logical sizes may differ from disk usage.")
    def start(action):
        group=tree.selection()[0] if tree.selection() else None
        if action=="scan":group=None
        elif group not in RULES:return messagebox.showinfo("Cleanup","Choose a group with a cleanup rule.")
        if action in ("clean","restore"):
            msg="Move eligible files into compressed quarantine?" if action=="clean" else "Restore files without overwriting existing files?"
            if not messagebox.askyesno(group,msg):return
        for b in buttons:b.state(["disabled"])
        summary.set("Checking files…")
        def work():
            try:
                with lock(base):r=run(home,base,action,group)
                events.put(r["stats"])
            except Exception as e:events.put(type(e).__name__)
        threading.Thread(target=work,daemon=False).start()
    def tick():
        try:result=events.get_nowait()
        except queue.Empty:pass
        else:
            for b in buttons:b.state(["!disabled"])
            if isinstance(result,str):summary.set("Could not complete the operation. Wait for other scans to finish and retry. "+result)
            else:
                show()
                if result.get("conflicts"):detail.set("Destination files exist. Saved versions remain in quarantine.")
        root.after(250,tick)
    for label,action in [("Scan again","scan"),("Clean group","clean"),("Toggle protection","protect"),("Restore group","restore")]:
        b=ttk.Button(foot,text=label,command=lambda a=action:start(a))
        b.pack(side="left",padx=(0,8))
        buttons.append(b)
    tree.bind("<<TreeviewSelect>>",select)
    policy=read_json(base/"retention.json",{}).get("expire_after_days")
    ttk.Label(foot,text="Seven-day quarantine" if policy==7 else "Automatic expiration off").pack(side="right")
    show()
    if test:
        root.update()
        assert tree.get_children()
        root.destroy()
        return
    if not tree.get_children():start("scan")
    tick()
    if parent is None:root.mainloop()
    return tree

def main():
    if os.name!="nt":raise SystemExit("Windows only")
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["scan","clean","daily","gui","test-ui"],default="scan",nargs="?")
    args=parser.parse_args()
    home=Path.home()
    base=Path(__file__).absolute().parent/"disk-care"
    if args.action in ("gui","test-ui"):
        gui(home,base,args.action=="test-ui")
        return
    with lock(base):
        report=run(home,base,args.action)
        print(json.dumps(dict(stats=report["stats"],free=report["free"],
                              ready=sum(x["ready"] for x in report["rows"].values()))))
        if report["stats"].get("errors"):raise SystemExit(2)

if __name__=="__main__":main()
