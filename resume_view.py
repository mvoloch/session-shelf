"""Read-only resume view. A title match never establishes a parent relationship."""
from collections import Counter
from datetime import datetime
import time
import unicodedata


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if not unicodedata.combining(c))


def when(row):
    try:
        return datetime.fromisoformat(row['date']).timestamp()
    except (ValueError,TypeError,OverflowError,OSError):
        return 0


def organize(records, query='', mode=0, now=None):
    now=time.time() if now is None else now
    keys=[(r['source'],r['id']) for r in records]
    counts=Counter(keys)
    unique={k:i for i,k in enumerate(keys) if counts[k]==1}
    out=[]
    for i,row in enumerate(records):
        ts=when(row)
        active=row.get('running') is True
        recent=0<=now-ts<=7*86400
        if mode==0 and not (active or recent):continue
        if mode==1 and not active:continue
        chain=[]
        cursor=i
        seen={i}
        while True:
            parent=records[cursor].get('parent')
            if not isinstance(parent,str) or not parent:break
            j=unique.get((row['source'],parent))
            if j is None or j in seen or len(chain)>=32:
                if j in seen:chain=[]
                break
            seen.add(j)
            chain.append(j)
            cursor=j
        if mode==2 and not chain:continue
        titles=[records[j]['title'] for j in reversed(chain)]+[row['title']]
        topic=' › '.join(titles)
        last=row.get('last','')
        if not isinstance(last,str):last=''
        text=fold(' '.join([row['source'],row['project'],topic,last,row['id']]))
        if not all(word in text for word in fold(query).split()):continue
        label='Em execução' if active else ('Recente' if recent else 'Anterior')
        out.append((i,label,topic,chain,last))
    return sorted(out,key=lambda x:(x[1]!='Em execução',-when(records[x[0]])))


def compact(rows,records):
    seen=set()
    for item in rows:
        row=records[item[0]]
        project=fold(row['project'])
        k=row['source'],project
        if item[1]!='Em execução' and k in seen and project not in ('','a classificar'):
            continue
        seen.add(k)
        yield item


def panel(parent,open_row=None,refresh=None):
    import tkinter as tk
    from tkinter import ttk
    box=ttk.Frame(parent,padding=14)
    box.pack(fill='both',expand=True)
    bar=ttk.Frame(box)
    bar.pack(fill='x')
    ttk.Label(bar,text='Onde parei',font=('Segoe UI',15,'bold')).pack(side='left')
    mode=ttk.Combobox(bar,state='readonly',width=23,values=['Últimos 7 dias','Em execução','Com origem vinculada','Todas as conversas'])
    mode.current(0)
    mode.pack(side='left',padx=12)
    term=tk.StringVar()
    brief=tk.BooleanVar(value=True)
    ttk.Checkbutton(bar,text='Uma por projeto e origem',variable=brief).pack(side='left')
    ttk.Label(bar,text='Assunto ou projeto').pack(side='left')
    ttk.Entry(bar,textvariable=term).pack(side='left',expand=True,fill='x',padx=8)
    if refresh:ttk.Button(bar,text='Atualizar',command=refresh).pack(side='right')
    summary=tk.StringVar()
    ttk.Label(box,textvariable=summary,padding=(0,8)).pack(anchor='w')
    tree=ttk.Treeview(box,columns=('Estado','Data local','Origem','Projeto','Assunto e continuação'),show='headings',selectmode='browse')
    for name,w in zip(tree['columns'],(110,130,130,170,475)):
        tree.heading(name,text=name)
        tree.column(name,width=w,stretch=w>170)
    footer=ttk.Frame(box,padding=(0,10))
    footer.pack(side='bottom',fill='x')
    info=tk.StringVar()
    ttk.Label(footer,textvariable=info,wraplength=960,justify='left').pack(anchor='w')
    scroll=ttk.Scrollbar(box,command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    tree.pack(fill='both',expand=True)
    records=[]
    shown={}
    def choose(origin=False):
        if not tree.selection():return
        i=int(tree.selection()[0])
        chain=shown[i][3]
        if origin and not chain:return
        j=chain[0] if origin else i
        if open_row:open_row(records[j])
        elif origin:
            mode.current(3)
            term.set('')
            tree.selection_set(str(j))
            tree.see(str(j))
    def select(*_):
        if not tree.selection():return
        i=int(tree.selection()[0])
        _,label,topic,chain,last=shown[i]
        previous.configure(state='normal' if chain else 'disabled')
        info.set(topic+'  ·  '+records[i]['id'][:12]+'\n'+('Último pedido disponível · '+last[:360] if last else 'Sem trecho disponível nesta fonte.'))
    if open_row:
        ttk.Button(footer,text='Ver conversa',command=choose).pack(side='left',pady=6)
        tree.bind('<Double-1>',lambda e:choose())
    previous=ttk.Button(footer,text='Voltar à conversa anterior',command=lambda:choose(True))
    previous.pack(side='left',padx=8)
    tree.bind('<<TreeviewSelect>>',select)
    def draw(*_):
        tree.delete(*tree.get_children())
        shown.clear()
        info.set('')
        previous.configure(state='disabled')
        rows=organize(records,term.get(),mode.current())
        if brief.get() and not term.get() and mode.current()==0:
            rows=list(compact(rows,records))
        for item in rows:
            i,label,topic,chain,last=item
            shown[i]=item
            r=records[i]
            stamp=when(r)
            date=datetime.fromtimestamp(stamp).strftime('%d/%m %H:%M') if stamp else '—'
            tree.insert('','end',iid=str(i),values=(label,date,r['source'],r['project'],topic))
        if rows:tree.selection_set(str(rows[0][0]))
        summary.set(f'{len(rows)} conversas · '+('Execução informada pelo aplicativo na última leitura. Recente indica data de atividade ou do arquivo.' if refresh else 'Catálogo local. A data não confirma execução. Importe suas conversas na primeira aba.'))
    def update(items):
        records[:]=items
        if not refresh and records and not organize(records):
            mode.current(3)
        draw()
    mode.bind('<<ComboboxSelected>>',draw)
    term.trace_add('write',draw)
    brief.trace_add('write',draw)
    return update,tree
