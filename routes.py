"""Resolve local session destinations from installed desktop metadata, never from prompts."""
from pathlib import Path
import re, json, collections, os

UUID=r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"

class Routes:
    def __init__(self,home,*,bridge=None,roots=None):
        self.home=home
        self.bridge=bridge
        self.roots=roots if roots is not None else {"Ultra":home/"AppData/Roaming/Claude/claude-code-sessions",
                    "Empresa":home/".claude-enterprise/claude-code-sessions"}
        self.by_id=collections.defaultdict(list)
        self.local=collections.Counter()
        self.errors=0
        for owner,root in self.roots.items():
            for p in root.rglob("local_*.json"):
                self.local[p.stem.lower()]+=1
                try:
                    if len(p.relative_to(root).parts)>5 or p.resolve()!=p:
                        self.errors+=1
                        continue
                    j=json.loads(p.read_bytes())
                    ident=j.get("cliSessionId")
                    if isinstance(ident,str) and re.fullmatch(UUID,ident):
                        self.by_id[ident].append((owner,p,j))
                except (ValueError,OSError):
                    self.errors+=1

    def folder_warning(self,source,ident):
        if source.startswith("T3 · ") and ident.startswith("import:claudeAgent"):
            ident=ident.split(":")[-1]
        elif not source.startswith("Claude · "):
            return ""
        rows=self.by_id.get(ident,[])
        if len(rows)!=1 or rows[0][0]!=source.split(" · ")[-1]:
            return ""
        j=rows[0][2]
        cwd=j.get("cwd")
        if not cwd:
            return "Pasta de trabalho não informada. Consulte o histórico local."
        for value in (cwd,j.get("worktreePath")):
            if not value:continue
            try:
                p=Path(value)
                if p.is_absolute() and not p.drive.startswith(chr(92)*2) and p.is_dir():
                    continue
            except (TypeError,ValueError,OSError):
                pass
            return "Pasta de trabalho indisponível. A retomada foi bloqueada para evitar abrir em outra pasta."
        return ""

    def resolve(self,source,ident,conflict=False):
        if source in ("Codex","T3 · Codex"):
            if source!="Codex":
                if not ident.startswith("import:codex:"):return None
                ident=ident[13:]
            if re.fullmatch(UUID,ident):
                return ("Codex","codex://threads/"+ident)
            return None
        if conflict or self.folder_warning(source,ident):return None
        if source.startswith("T3 · ") and ident.startswith("import:claudeAgent"):
            if conflict:return None
            ident=ident.split(":")[-1]
        elif not source.startswith("Claude · "):
            return None
        rows=self.by_id.get(ident,[])
        if len(rows)!=1:return None
        owner,p,j=rows[0]
        if source.split(" · ")[-1]!=owner or j.get("scheduledTaskId"):return None
        if not re.fullmatch("local_"+UUID,p.stem) or p.stem!=j.get("sessionId"):return None
        if self.local[p.stem]!=1:return None
        if not self.bridge:return None
        return ("Claude "+owner,self.bridge+p.stem)

    def launch(self,source,ident,conflict=False):
        dest=self.resolve(source,ident,conflict)
        if not dest:raise ValueError(self.folder_warning(source,ident) or "Sem destino confirmado.")
        if dest[0].startswith("Claude "):
            current=Routes(self.home,bridge=self.bridge,roots=self.roots)
            if current.resolve(source,ident,conflict)!=dest or current.errors:
                raise ValueError("Confira a conta e atualize o catálogo.")
        os.startfile(dest[1])
        return dest[0]
