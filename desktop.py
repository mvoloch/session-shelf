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
    import sys
    if sys.argv[1:] == ['--tour']:
        import tour
        tour.run()
    elif sys.argv[1:] == ['--daily-care']:
        import background
        sys.exit(background.run())
    elif sys.argv[1:] == ['--tick']:
        from jobs import Jobs
        sys.exit(2 if Jobs().run() == 'partial' else 0)
    elif sys.argv[1:] == ['--disk-check']:
        import space_review
        kinds = {item['kind'] for item in space_review.sample()['items']}
        sys.exit(0 if kinds == {'related','quiet','packages','loose','copies'} else 2)
    elif sys.argv[1:] == ['--practice-check']:
        import lab19
        sys.exit(0 if lab19.practice()['status']=='passed' and lab19.practice_codex()['status']=='passed' else 2)
    elif sys.argv[1:] == ['--check']:
        import tour, setup_flow, setup_peer, shell_app, webview
        from webview.platforms import winforms
        import checkup, daily, space_review
        if 'spaceResults' not in shell_app.page() or 'dailyDialog' not in shell_app.page() or 'workspaceCheck' not in shell_app.page() or 'search-topic' not in shell_app.page() or 'pick-apps' not in shell_app.page() or 'goalChooser' not in shell_app.page() or 'pilotReview' not in shell_app.page() or 'originalQuestion' not in shell_app.page() or 'sidebarPanel' not in shell_app.page() or 'continuityActions' not in shell_app.page() or 'libraryView' not in shell_app.page() or 'setupView' not in shell_app.page() or not tour.Tour().call('load', {})['ok']:
            sys.exit(1)
        for file in ('sources','volumes','discovery','assessment','survey'):
            compile(shell_app.Path(__file__).with_name(file+'.py').read_bytes(),file,'exec')
    else:
        run()
