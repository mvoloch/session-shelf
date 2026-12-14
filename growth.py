"""Local disk deltas. Never open monitored files or change a provider's data."""
import os
import json
import gzip
import time
import shutil
import stat
import tempfile
from datetime import datetime
from pathlib import Path
from collections import Counter

SKIP = {'vm_bundles','vmware','virtual machines','virtualbox vms','wsl','docker',
        'hyper-v','virtual hard disks','ext4','virtualbox','.vagrant.d','vms','apkstart-west'}
LIMIT = 1024**2


def blocked(s):
    return stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0) & 0x441400


def local(path):
    path=Path(path)
    if not path.is_absolute() or '..' in path.parts or path.drive.startswith('\\\\'):
        raise ValueError("Selecione uma pasta local.")
    for p in [*reversed(path.parents),path]:
        if p.name.casefold() in SKIP or blocked(p.lstat()):
            raise ValueError("Pasta vinculada, virtual ou sob demanda.")
    return path


def sample(roots, floor=LIMIT):
    roots=[Path(p) for p in roots]
    if not roots or len({p.drive for p in roots})!=1:
        raise ValueError("Escolha pastas do mesmo disco.")
    for i,p in enumerate(roots):
        if any(p.is_relative_to(q) or q.is_relative_to(p) for q in roots[:i]):
            raise ValueError("Pastas sobrepostas.")
    stats=Counter()
    files={}
    groups={}
    start=time.time()
    for root in roots:
        try:
            local(root)
        except (OSError,ValueError):
            stats['unavailable']+=1
            continue
        total=0
        todo=[str(root)]
        while todo:
            folder=todo.pop()
            try:
                if blocked(os.lstat(folder)):
                    stats['excluded']+=1
                    continue
                with os.scandir(folder) as entries:
                    for e in entries:
                        try:
                            n=e.name.casefold()
                            if n in SKIP or n.endswith(('.vhd','.vhdx','.vdi','.vmdk','.vmx','.avhdx','.qcow2')):
                                stats['excluded']+=1
                                continue
                            s=e.stat(follow_symlinks=False)
                            if blocked(s):
                                stats['excluded']+=1
                            elif stat.S_ISDIR(s.st_mode):
                                todo.append(e.path)
                            elif stat.S_ISREG(s.st_mode):
                                stats['files']+=1
                                total+=s.st_size
                                if s.st_size>=floor:
                                    files[e.path]=s.st_size
                        except OSError:
                            stats['errors']+=1
            except OSError:
                stats['errors']+=1
        groups[str(root)]=total
    return dict(start=start,end=time.time(),last=shutil.disk_usage(roots[0].anchor).free,
                scope=sorted(map(str,roots)),floor=floor,stats=stats,groups=groups,files=files)


def record(folder, snapshot, slots=48):
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    local(folder)
    # Rotate only our own fixed slots. No pruning of user files.
    target=next((folder/f'sample-{i:02}.json.gz' for i in range(slots)
                 if not os.path.lexists(folder/f'sample-{i:02}.json.gz')),None)
    if target is None:
        candidates=[folder/f'sample-{i:02}.json.gz' for i in range(slots)]
        for p in candidates:
            local(p)
        target=min(candidates,key=lambda p:p.stat().st_mtime_ns)
        with gzip.open(target,'rt',encoding='utf8') as f:
            if json.load(f).get('format')!='shelf-growth-v1':
                raise ValueError('Arquivo desconhecido.')
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
        tmp.write(gzip.compress(json.dumps(dict(snapshot,format='shelf-growth-v1')).encode(),1))
    os.replace(tmp.name,target)


def capture(folder,roots):
    snap=sample(roots)
    if not snap['groups']:
        raise ValueError('Nenhuma pasta acessível.')
    record(folder,snap)
    return snap


def compare(old,new,key):
    if old['scope']!=new['scope'] or old['floor']!=new['floor']:
        raise ValueError('Medições incompatíveis.')
    a,b=old[key],new[key]
    result=[]
    for path in a.keys()|b.keys():
        left,right=a.get(path),b.get(path)
        if left==right:
            continue
        if left is None or right is None:
            status='Entrou na lista' if left is None else 'Saiu da lista'
            delta=None
        else:
            delta=right-left
            status='Cresceu' if delta>0 else 'Diminuiu'
        result.append((path,left,right,delta,status))
    return sorted(result,key=lambda x:(x[3] is None,-(x[3] or 0),-max(x[1] or 0,x[2] or 0),x[0]))


def load(path):
    with gzip.open(local(path),'rt',encoding='utf8') as f:
        item=json.load(f)
    if item['format']!='shelf-growth-v1':
        raise ValueError('Formato inesperado')
    return item


def panel(parent,folder,manual=False):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    outer=ttk.Frame(parent,padding=14)
    outer.pack(fill='both',expand=True)
    heading=tk.StringVar(value='Medições locais')
    ttk.Label(outer,textvariable=heading,font=('Segoe UI',12,'bold')).pack(anchor='w')
    controls=ttk.Frame(outer,padding=(0,10))
    controls.pack(fill='x')
    def field(items,width):
        w=ttk.Combobox(controls,values=items,width=width,state='readonly')
        w.current(0)
        w.pack(side='left',padx=3)
        return w
    view=field(['Arquivos','Pastas'],12)
    period=field(['Última leitura','Últimas 24 horas','Desde o início'],18)
    kind=field(['Todas as mudanças','Cresceu','Diminuiu','Entrou na lista','Saiu da lista'],19)
    query=tk.StringVar()
    ttk.Entry(controls,textvariable=query,width=22).pack(side='left',padx=5)
    summary=tk.StringVar()
    ttk.Label(outer,textvariable=summary).pack(anchor='w')
    ttk.Label(outer,text='Tamanhos lógicos. Arquivos a partir de 1 MiB. Entrar ou sair da lista pode indicar mudança de nome, limite de tamanho ou falha de leitura.').pack(anchor='w',pady=6)
    table=ttk.Treeview(outer,show='headings',columns=('Estado','Antes (MB)','Agora (MB)','Variação (MB)','Caminho'))
    for k,width in zip(table['columns'],(125,100,100,115,550)):
        table.heading(k,text=k)
        table.column(k,width=width,anchor='w' if k in ('Estado','Caminho') else 'e',stretch=k=='Caminho')
    full=tk.StringVar()
    ttk.Entry(outer,state='readonly',textvariable=full).pack(side='bottom',fill='x',pady=6)
    table.bind('<<TreeviewSelect>>',lambda e:full.set(table.item(table.selection()[0],'values')[-1]) if table.selection() else None)
    scroll=ttk.Scrollbar(outer,command=table.yview)
    scroll.pack(side='right',fill='y')
    table.configure(yscrollcommand=scroll.set)
    table.pack(fill='both',expand=True)
    snapshots=[]
    def draw(*args):
        table.delete(*table.get_children())
        full.set('')
        if not snapshots:return
        new=snapshots[-1]
        candidates=[s for s in snapshots[:-1] if s['scope']==new['scope'] and s['floor']==new['floor']]
        stamp=lambda s:datetime.fromtimestamp(s['end']).strftime('%d/%m %H:%M:%S')
        if not candidates:
            heading.set('Primeira medição · '+stamp(new))
            summary.set(f"{len(new['groups'])} pastas. Repita a medição das mesmas pastas para comparar.")
            return
        old=candidates[-1]
        if period.current()==1:
            old=min(candidates,key=lambda s:abs(new['end']-s['end']-86400))
        elif period.current()==2:old=candidates[0]
        heading.set(f"{stamp(old)} até {stamp(new)}    ·    Espaço livre no disco { (new['last']-old['last'])/1e9:+.3f} GB")
        rows=compare(old,new,'files' if not view.current() else 'groups')
        term=query.get().casefold()
        rows=[x for x in rows if term in x[0].casefold() and (not kind.current() or kind.get()==x[4])]
        errors=sum(s['stats'].get(k,0) for s in (old,new) for k in ('errors','unavailable'))
        summary.set(f"{len(rows)} alterações · exibindo até 500 · {errors} falhas de leitura nas duas medições · cobertura parcial do disco")
        def mb(n,sign=False):
            if n is None:return '—'
            return (f'{n/1e6:+.3f}' if sign else f'{n/1e6:.3f}').replace('.',',')
        for path,l,r,d,status in rows[:500]:
            table.insert('','end',values=(status,mb(l),mb(r),mb(d,True),path))
    def refresh():
        try:
            snapshots[:]=sorted((load(p) for p in folder.glob('sample-??.json.gz')),key=lambda s:s['end'])
            heading.set('Ainda sem medições')
            summary.set('Selecione uma pasta para iniciar.' if manual else 'Aguardando a rotina automática.')
            draw()
        except (OSError,ValueError,KeyError,EOFError,TypeError):
            snapshots.clear()
            draw()
            heading.set('Não foi possível ler o histórico.')
            summary.set('Verifique os arquivos de medição locais.')
    if manual:
        def measure():
            path=filedialog.askdirectory(parent=outer)
            if not path:return
            try:
                root=local(Path(path))
                if folder.is_relative_to(root):raise ValueError('Escolha uma pasta que não inclua os relatórios.')
                capture(folder,[root])
                refresh()
            except (ValueError,OSError) as exc:messagebox.showerror('Medição',str(exc),parent=outer)
        ttk.Button(controls,text='Medir pasta',command=measure).pack(side='left')
    ttk.Button(controls,text='Atualizar',command=refresh).pack(side='left')
    for w in (view,period,kind):w.bind('<<ComboboxSelected>>',draw)
    query.trace_add('write',draw)
    refresh()
    return table
