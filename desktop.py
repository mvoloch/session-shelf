import shelf
from shell_app import run
from workspace import catalog

def filtered(rows, text, latest):
    terms=shelf.fold(text).split()
    ordered=sorted(rows,key=lambda x:x['date'],reverse=True)
    selected=(r for r in ordered if all(t in shelf.fold(' '.join(r[k] for k in
                ('source','id','title','project','date'))) for t in terms))
    return list(shelf.select(selected,newest=latest))


if __name__ == '__main__':
    run()
