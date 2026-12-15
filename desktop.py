"""Portable, local Session Shelf desktop. No automatic provider changes."""
import json
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import cleanup
import growth
import resume_view
import timeline
import native
import projects
import review
import shelf
from vault import Vault


def catalog(path):
    rows=[]
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                item=json.loads(line)
                if not all(isinstance(item.get(k),str) for k in ('date','source','id','title','project')):
                    raise ValueError('Campos obrigatórios ausentes.')
                rows.append(item)
    return rows


def filtered(rows, text, latest):
    terms=shelf.fold(text).split()
    ordered=sorted(rows,key=lambda x:x['date'],reverse=True)
    selected=(r for r in ordered if all(t in shelf.fold(' '.join(r[k] for k in
                ('source','id','title','project','date'))) for t in terms))
    return list(shelf.select(selected,newest=latest))


def gui(test=False):
    root=tk.Tk()
    root.title('Session Shelf')
    root.geometry('1160x690')
    if test:root.withdraw()
    tabs=ttk.Notebook(root)
    tabs.pack(fill='both',expand=True,padx=12,pady=12)
    def tab(name):
        f=ttk.Frame(tabs,padding=12)
        tabs.add(f,text='  '+name+'  ')
        return f
    page=tab('Conversas e cofre')
    resume_update,resume_tree=resume_view.panel(tab('Onde parei'))
    topic_update,topic_tree,follow_topic,_=timeline.panel(tab('Linha do tempo'))
    org=tab('Projetos')
    review_tab=tab('Revisar arquivos')
    care=tab('Limpeza')
    growth.panel(tab('Uso do espaço'),Path.home()/'.session-shelf'/'growth',manual=True)
    status=tk.StringVar(value='Exemplo fictício. Abra um catálogo ou transcrições de uma única conta.')
    ttk.Label(root,textvariable=status,padding=10).pack(side='bottom',fill='x')
    def button(parent,name,fn):
        def click():
            try:fn()
            except Exception as exc:
                messagebox.showerror('Session Shelf',str(exc)[:250],parent=root)
        ttk.Button(parent,text=name,command=click).pack(side='left',padx=3)
    def bar(parent):
        f=ttk.Frame(parent)
        f.pack(fill='x',pady=6)
        return f
    def grid(parent,cols):
        t=ttk.Treeview(parent,columns=[k for k,_ in cols],show='headings',selectmode='browse')
        for k,w in cols:
            t.heading(k,text=k)
            t.column(k,width=w)
        scroll=ttk.Scrollbar(parent,command=t.yview)
        scroll.pack(side='right',fill='y')
        t.configure(yscrollcommand=scroll.set)
        t.pack(fill='both',expand=True)
        return t
    choices=bar(page)
    search=bar(page)
    query=tk.StringVar()
    latest=tk.BooleanVar(value=True)
    ttk.Entry(search,textvariable=query).pack(side='left',fill='x',expand=True)
    ttk.Checkbutton(search,text='Última por projeto',variable=latest).pack(side='left')
    t=grid(page,[('Data',150),('Origem',115),('Projeto',200),('Assunto',520)])
    rows=catalog(Path(__file__).with_name('example.jsonl'))
    topic_update(rows)
    resume_update([dict(row,running=False) for row in rows])
    def refresh(*args):
        t.delete(*t.get_children())
        for row in filtered(rows,query.get(),latest.get()):
            t.insert('','end',values=[row[k] for k in ('date','source','project','title')])
    for v in (query,latest):v.trace_add('write',refresh)
    def load(single):
        paths=filedialog.askopenfilenames(filetypes=[('JSONL','*.jsonl')])
        if not paths:return
        if single and len(paths)!=1:raise ValueError('Escolha um catálogo.')
        pending=[Path(x) for x in paths]
        for path in pending:cleanup.check(path)
        records=catalog(pending[0]) if single else []
        skipped=[]
        if not single:
            for path in pending:
                try:
                    records.append(native.preview(path))
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                    detail=str(exc) if type(exc) is ValueError else "Formato inválido ou leitura indisponível"
                    skipped.append(f'{path.name} — {detail}')
            if skipped:
                messagebox.showwarning("Arquivos para revisar",f'{len(skipped)} sem associação segura.\n'+'\n'.join(skipped[:8]),parent=root)
            if not records:
                return
        rows[:]=records
        topic_update(rows)
        resume_update([dict(row,running=False) for row in rows])
        query.set('')
        status.set(f'{len(rows)} registros locais. O cofre guarda arquivos inteiros selecionados na operação.')
    def archive(save):
        selected=None
        if save:
            selected=filedialog.askopenfilename(title='Guardar um JSONL inteiro',filetypes=[('JSONL','*.jsonl')])
            if not selected:return
            cleanup.check(Path(selected))
        exe=filedialog.askopenfilename(title='Escolha o executável oficial do restic')
        if not exe:return
        repo=filedialog.askdirectory(title='Cofre restic local. Para iniciar, use uma pasta vazia.')
        if not repo:return
        password=simpledialog.askstring('Cofre','Senha do cofre. Guarde uma cópia fora do computador.',show='*')
        if not password:return
        if save and not any(Path(repo).iterdir()):
            if simpledialog.askstring('Novo cofre','Repita a senha',show='*')!=password:
                raise ValueError('Senhas diferentes.')
        vault=Vault(exe,repo,password)
        if save:
            sid=vault.save(Path(selected))
            status.set('Arquivo conferido por releitura. ID '+sid[:12])
        else:
            items=vault.entries()
            if not items:raise ValueError('Nenhuma versão do Session Shelf neste cofre.')
            dialog=tk.Toplevel(root)
            dialog.title('Escolha a versão para recuperar')
            dialog.geometry('670x430')
            actions=bar(dialog)
            versions=grid(dialog,[('Data',225),('ID',395)])
            for date,sid in items:versions.insert('','end',iid=sid,values=(date,sid))
            def restore():
                if not versions.selection():return
                dest=filedialog.askdirectory(parent=dialog,title='Pasta para a nova cópia')
                if dest:
                    output=vault.restore(versions.selection()[0],Path(dest))
                    status.set('Recuperado em '+str(output))
                    dialog.destroy()
            button(actions,'Recuperar em pasta nova',restore)
    button(choices,'Abrir catálogo',lambda:load(True))
    button(choices,'Importar transcrições',lambda:load(False))
    button(choices,'Guardar JSONL',lambda:archive(True))
    button(choices,'Recuperar',lambda:archive(False))
    refresh()
    edit=bar(org)
    category=tk.StringVar(value=projects.CATEGORIES[0])
    ttk.Combobox(edit,state='readonly',textvariable=category,values=projects.CATEGORIES[:-1]).pack(side='left')
    name=tk.StringVar()
    ttk.Entry(edit,textvariable=name).pack(side='left',padx=6)
    tree=grid(org,[('Categoria',160),('Nome',240),('Caminho',620)])
    current=[]
    def show_projects():
        base=current[0]
        report=projects.inspect(base,[])
        tree.delete(*tree.get_children())
        for item in report['projects']:
            tree.insert('','end',values=(item['category'],item['name'],item['path']))
        for warning in report['issues']:tree.insert('','end',values=('Revisar','',warning))
        status.set(f"{base} · {len(report['issues'])} alertas")
    def choose():
        path=filedialog.askdirectory(title='Raiz de projetos')
        if not path:return
        base=Path(path)
        cleanup.check(base)
        if any(not (base/c).exists() for c in projects.CATEGORIES):
            if not messagebox.askyesno('Projetos','Criar as categorias ausentes em '+path+'?'):return
            for c in projects.CATEGORIES:(base/c).mkdir(exist_ok=True)
        current[:]=[base]
        show_projects()
    def create():
        if not current:raise ValueError('Escolha a raiz.')
        projects.create(current[0],[],category.get(),name.get())
        show_projects()
    button(edit,'Escolher raiz',choose)
    button(edit,'Criar projeto',create)
    load_report=bar(review_tab)
    ttk.Label(load_report,text='Somente leitura. Escolha um relatório de arquivos para revisão.').pack(side='left')
    view=ttk.Frame(review_tab)
    view.pack(fill='both',expand=True)
    def inspect_files():
        src=filedialog.askopenfilename(filetypes=[('Relatório','*.json')])
        if src:
            for child in view.winfo_children():child.destroy()
            review.panel(view,src)
    button(load_report,'Abrir relatório',inspect_files)
    def scan_folder():
        directory=filedialog.askdirectory(title='Pasta local para revisar sem apagar')
        if directory:
            report=review.scan(directory)
            for child in view.winfo_children():child.destroy()
            review.panel(view,report)
    button(load_report,'Examinar pasta',scan_folder)
    def enable():
        base=Path.home()/'.session-shelf'/'disk-care'
        cleanup.check(base)
        base.mkdir(parents=True,exist_ok=True)
        start.destroy()
        cleanup.gui(Path.home(),base,parent=care)
    start=bar(care)
    ttk.Label(start,text='A medição grava um relatório privado no seu perfil.').pack(side='left')
    button(start,'Medir caches locais',enable)
    if test:
        root.update()
        assert t.get_children() and len(tabs.tabs())==7
        topic_tree.selection_set('4')
        follow_topic()
        assert topic_tree.exists('2') and topic_tree.exists('5')
        root.destroy()
        return
    root.mainloop()


if __name__=='__main__':
    gui('--smoke' in sys.argv)
