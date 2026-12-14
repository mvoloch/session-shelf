"""Read-only review of a local orphan report. No file launch or deletion."""
import json
import os
import time
import re
import stat
from pathlib import Path
from datetime import datetime

REASONS = {'cache':'Cache possível','temp':'Em pasta temporária','copy':'Nome de cópia',
           'old':'Versão antiga','bak':'Backup','orig':'Original','log':'Registro técnico',
           'dmp':'Diagnóstico','tmp':'Temporário','part':'Download parcial',
           'partial':'Parcial','download':'Download','crdownload':'Download parcial','rej':'Alteração rejeitada'}


def scan(root, now=None):
    root=Path(root)
    now=time.time() if now is None else now
    def protected(p):
        s=p.lstat()
        return stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x441400
    if (not root.is_absolute() or root.drive.startswith(chr(92)*2) or '..' in root.parts
            or any(protected(p) for p in [*reversed(root.parents),root]) or not root.is_dir()):
        raise ValueError('Escolha uma pasta local sem links.')
    result={'time':now,'stats':{'errors':0},'review':[]}
    skip={'.git','vmware','vm_bundles','virtual machines','virtualbox vms','worktrees','.worktrees'}
    todo=[root]
    while todo:
        folder=todo.pop()
        try:
            if protected(folder) or folder.name.casefold() in skip:continue
            for p in folder.iterdir():
                try:
                    if protected(p):continue
                    if p.is_dir():
                        todo.append(p)
                        continue
                    s=p.lstat()
                    age=int((now-s.st_mtime)//86400)
                    if age<7 or not stat.S_ISREG(s.st_mode):continue
                    ext=p.suffix[1:].casefold()
                    if ext in ('vmdk','vhdx','vhd','vdi','qcow2','vmx','avhdx'):continue
                    if ext in REASONS:kind=ext
                    elif re.search(r'\(\d+\)| - (cópia|copy)$',p.stem,re.I):kind='copy'
                    else:continue
                    result['review'].append((str(p),kind,s.st_size,age))
                except OSError:result['stats']['errors']+=1
        except OSError:result['stats']['errors']+=1
    result['review'].sort(key=lambda x:-x[2])
    return result


def matches(rows, category, query):
    for path, kind, size, days in rows:
        if (category == 'Todos' or category == kind) and query.casefold() in path.casefold():
            yield path,kind,size,days


def panel(parent, report):
    import tkinter as tk
    from tkinter import ttk
    box = ttk.Frame(parent,padding=14)
    box.pack(fill='both',expand=True)
    head = tk.StringVar()
    ttk.Label(box,textvariable=head).pack(anchor='w')
    ttk.Label(box,text='Indícios para revisão manual. A idade e o nome não comprovam que o arquivo pode ser apagado.',padding=(0,8)).pack(anchor='w')
    tools=ttk.Frame(box)
    tools.pack(fill='x')
    category=tk.StringVar(value='Todos')
    term=tk.StringVar()
    types=ttk.Combobox(tools,state='readonly',textvariable=category,width=16)
    types.pack(side='left')
    ttk.Entry(tools,textvariable=term).pack(side='left',fill='x',expand=True,padx=8)
    table=ttk.Treeview(box,columns=('Motivo','MB','Dias','Arquivo'),show='headings')
    for col,width in zip(table['columns'],(180,90,65,640)):
        table.heading(col,text=col)
        table.column(col,width=width,stretch=col=='Arquivo')
    active=tk.StringVar()
    ttk.Entry(box,textvariable=active,state='readonly').pack(side='bottom',fill='x')
    scroll=ttk.Scrollbar(box,command=table.yview)
    scroll.pack(side='right',fill='y')
    table.configure(yscrollcommand=scroll.set)
    table.pack(fill='both',expand=True,pady=8)
    data={}
    offset=[0]
    def refresh(*args):
        rows=list(matches(data['review'],category.get(),term.get()))
        offset[0]=min(offset[0],max(0,(len(rows)-1)//250*250))
        first=offset[0]
        table.delete(*table.get_children())
        active.set('')
        for p,k,s,d in rows[first:first+250]:
            table.insert('','end',values=(REASONS.get(k,k),f'{s/1e6:.3f}',d,p))
        date=datetime.fromtimestamp(data['time']).strftime('%d/%m/%Y %H:%M')
        head.set(f"{date}   ·   {len(rows)} candidatos   ·   página {1+first//250}   ·   {data['stats'].get('errors',0)} erros na varredura")
    def load():
        try:
            incoming=report if isinstance(report,dict) else json.loads(Path(report).read_bytes())
            types['values']=['Todos',*sorted({x[1] for x in incoming['review']})]
            data.update(incoming)
            offset[0]=0
            refresh()
        except (OSError,KeyError,ValueError,TypeError):
            head.set('Relatório indisponível. Execute a varredura e recarregue.')
    def move(delta):
        if data:
            offset[0]=max(0,offset[0]+delta)
            refresh()
    def search(*args):
        offset[0]=0
        if data:refresh()
    for name,fn in [('Anterior',lambda:move(-250)),('Próxima',lambda:move(250)),('Recarregar',load)]:
        ttk.Button(tools,text=name,command=fn).pack(side='left')
    term.trace_add('write',search)
    category.trace_add('write',search)
    table.bind('<<TreeviewSelect>>',lambda e:active.set(table.item(table.selection()[0],'values')[-1]) if table.selection() else None)
    load()
    return table
