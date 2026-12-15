"""Read-only topic timelines. Similarity never changes session identities."""
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime

STOP = set("""para por com que dos das nos uma uns pelo pela sobre esse essa este esta
isso como mais quero pode fazer nova novo hoje ontem agora tambem aqui voce
projeto conversa sessao continuar continuar vamos preciso favor verificar
the and for with from this that new session project update please task review
code claude codex assistant chat prompt user arquivo texto partir pedido""".split())


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold())
                   if not unicodedata.combining(c))


def tokens(text):
    return [t for t in re.findall(r'[^\W_]+',norm(text)) if 3<=len(t)<=32
            and not t.isdigit() and t not in STOP and not re.fullmatch('[0-9a-f]{8,}',t)]


def stamp(row):
    try:
        return datetime.fromisoformat(row['date']).timestamp()
    except (KeyError,ValueError,TypeError,OSError,OverflowError):
        return None


class Timeline:
    def __init__(self,records):
        self.rows=list(records)
        self.times=list(map(stamp,self.rows))
        self.search=[]
        self.words=[]
        self.edges=defaultdict(set)
        self.freq=Counter()
        self.phrases=defaultdict(set)
        keys=defaultdict(list)
        for i,r in enumerate(self.rows):
            keys[r['source'],r['id']].append(i)
            text=r.get('last','')
            last=text if isinstance(text,str) else ''
            terms=tokens(r['title'])
            terms2=tokens(last[:360])
            self.words.append(set(terms+terms2))
            self.freq.update(self.words[-1])
            for a,b in zip(terms,terms[1:]):
                if a!=b:self.phrases[a+' '+b].add(i)
            self.search.append(' '.join(re.findall(r'[^\W_]+',norm(' '.join(
                (r['title'],last,r['project'],r['source'],r['id']))))))
        for i,r in enumerate(self.rows):
            parent=r.get('parent')
            if not isinstance(parent,str) or not parent:continue
            matches=keys.get((r['source'],parent),[])
            if len(matches)==1 and matches[0]!=i and len(keys[r['source'],r['id']])==1:
                self.edges[i].add(matches[0])
                self.edges[matches[0]].add(i)

    def suggestions(self):
        phrases=[p for p,ids in self.phrases.items() if len(ids)>1]
        def score(p):
            ids=self.phrases[p]
            sources={self.rows[i]['source'] for i in ids}
            return (-min(3,len(sources)),-max(self.times[i] or 0 for i in ids),-len(ids),p)
        return sorted(phrases,key=score)[:60]

    def find(self,text='',seed=None,project='',archived=False,reverse=True):
        terms=re.findall(r'[^\W_]+',norm(text))
        found=[]
        for i,r in enumerate(self.rows):
            if project and r['project']!=project:continue
            if not archived and r.get('archived'):continue
            if terms and not all(t in self.search[i] for t in terms):continue
            why='Busca' if terms else 'Conversa'
            if seed is not None:
                if i==seed:why='Selecionada'
                elif i in self.edges[seed]:why='Vínculo registrado'
                else:
                    common=self.words[i]&self.words[seed]
                    shared=sum(1+math.log((len(self.rows)+1)/(self.freq[w]+1)) for w in common)
                    total=sum(1+math.log((len(self.rows)+1)/(self.freq[w]+1))
                              for w in self.words[i]|self.words[seed])
                    if len(common)<2 or shared/max(1,total)<0.18:continue
                    why='Sugestão · '+', '.join(sorted(common,key=lambda w:(self.freq[w],w))[:3])
            found.append((i,why))
        return sorted(found,key=lambda x:(self.times[x[0]] is None,
            (-1 if reverse else 1)*(self.times[x[0]] or 0),x[0]))


def panel(parent,open_row=None,refresh=None):
    import tkinter as tk
    from tkinter import ttk
    box=ttk.Frame(parent,padding=14)
    box.pack(fill='both',expand=True)
    top=ttk.Frame(box)
    top.pack(fill='x')
    ttk.Label(top,text='Linha do tempo',font=('Segoe UI',15,'bold')).pack(side='left')
    ttk.Label(top,text='   Assunto').pack(side='left')
    topic=ttk.Combobox(top,width=30)
    topic.pack(side='left',padx=6,fill='x',expand=True)
    projects=ttk.Combobox(top,width=23,state='readonly')
    projects.pack(side='left',padx=6)
    ttk.Button(top,text='Buscar',command=lambda:draw(True)).pack(side='left')
    ttk.Button(top,text='Limpar',command=lambda:reset()).pack(side='left',padx=4)
    if refresh:ttk.Button(top,text='Atualizar',command=refresh).pack(side='left')
    tools=ttk.Frame(box)
    tools.pack(fill='x',pady=8)
    summary=tk.StringVar()
    ttk.Label(tools,textvariable=summary).pack(side='left')
    older=tk.BooleanVar()
    archived=tk.BooleanVar()
    for label,flag in [('Mais antigas primeiro',older),('Incluir arquivadas',archived)]:
        ttk.Checkbutton(tools,text=label,variable=flag,command=lambda:draw()).pack(side='right')
    columns=('Data local','Origem','Projeto','Conversa','Relação')
    tree=ttk.Treeview(box,show='headings',columns=columns,selectmode='browse')
    for k,w in zip(columns,(136,130,166,395,215)):
        tree.heading(k,text=k)
        tree.column(k,width=w,minwidth=70,stretch=k in ('Conversa','Relação'))
    tree.tag_configure('suggestion',foreground='#74521a')
    tree.tag_configure('direct',foreground='#006855')
    footer=ttk.Frame(box,padding=(0,8))
    footer.pack(side='bottom',fill='x')
    info=tk.StringVar()
    ttk.Label(footer,textvariable=info,wraplength=960,justify='left').pack(anchor='w')
    scroll=ttk.Scrollbar(box,command=tree.yview)
    scroll.pack(side='right',fill='y')
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(fill='both',expand=True)
    model=Timeline([])
    seed=None
    def selected():
        return int(tree.selection()[0]) if tree.selection() else None
    def detail(*_):
        i=selected()
        if i is None:return
        r=model.rows[i]
        why=tree.item(str(i),'values')[-1]
        info.set(f"{r['source']} · {r['id'][:12]} · {why}\n{r['title'][:180]}\n"+
                 str(r.get('last') or 'Sem trecho disponível.')[:260])
    def go():
        i=selected()
        if i is not None and open_row:open_row(model.rows[i])
    def related():
        nonlocal seed
        i=selected()
        if i is None:return
        seed=i
        topic.set('')
        projects.current(0)
        draw()
    def reset():
        topic.set('')
        projects.current(0)
        draw(True)
    def draw(clear=False):
        nonlocal seed
        if clear:seed=None
        tree.delete(*tree.get_children())
        matches=model.find(topic.get(),seed,projects.get() if projects.current()>0 else '',
                           archived.get(),not older.get())
        origins={model.rows[i]['source'] for i,_ in matches}
        summary.set(f'{len(matches)} conversas · {len(origins)} origens · '+
                    ('Por semelhança e vínculo' if seed is not None else 'Por data disponível'))
        info.set('Nenhuma correspondência. Experimente incluir arquivadas ou limpar a busca.')
        for i,why in matches:
            r=model.rows[i]
            dt=model.times[i]
            date=datetime.fromtimestamp(dt).strftime('%d/%m/%y %H:%M') if dt is not None else 'Sem data'
            tag='suggestion' if why.startswith('Sugestão') else 'direct' if why.startswith('Vínculo') else 'normal'
            title=('［Arquivada］ ' if r.get('archived') else '')+r['title']
            tree.insert('','end',iid=str(i),values=(date,r['source'],r['project'],title,why),tags=(tag,))
        if matches:
            pick=str(seed) if seed is not None and tree.exists(str(seed)) else str(matches[0][0])
            tree.selection_set(pick)
            tree.see(pick)
            detail()
    def update(records):
        nonlocal model
        old=projects.get()
        model=Timeline(records)
        choices=['Todos os projetos']+sorted({r['project'] for r in records if r['project']},key=norm)
        projects['values']=choices
        projects.current(choices.index(old) if old in choices else 0)
        topic['values']=model.suggestions()
        draw(True)
    tree.bind('<<TreeviewSelect>>',detail)
    topic.bind('<Return>',lambda e:draw(True))
    topic.bind('<<ComboboxSelected>>',lambda e:draw(True))
    projects.bind('<<ComboboxSelected>>',lambda e:draw(True))
    if open_row:
        ttk.Button(footer,text='Ver conversa',command=go).pack(side='left',pady=6)
        tree.bind('<Double-1>',lambda e:go())
    ttk.Button(footer,text='Seguir este assunto',command=related).pack(side='left',padx=6)
    ttk.Label(footer,text='Sugestões usam palavras em comum. Nenhuma conversa é movida.').pack(side='left')
    return update,tree,related,go
