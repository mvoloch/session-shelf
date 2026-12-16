"""Windows desktop shell. Only bundled markup is loaded."""
from pathlib import Path
from workspace import Workspace

class Bridge:
    def __init__(self, private):
        import threading
        self._lock = threading.Lock()
        self._tour = None
        self._service = Workspace(private)
        self._service.records = []

    def call(self, action, args):
        with self._lock:
            if self._tour:
                if action != 'exit-examples':
                    return self._tour.call(action,args)
                self._tour = None
                return self._service.call('load',{})
            if action == 'try-examples' and self._service.demo:
                from tour import Tour
                self._tour = Tour()
                return self._tour.call('load',{})
            return self._service.call(action, args)

def page():
    def read(name):
        return Path(__file__).with_name(name).read_text(encoding='utf8')
    return read('shelf.html').replace('/*STYLE*/',read('shelf.css')).replace('/*SCRIPT*/',read('shelf.js')+'\n'+read('operations.js')+'\n'+read('onboarding.js')+'\n'+read('library.js')+'\n'+read('continuity.js')+'\n'+read('sidebar.js')+'\n'+read('originals.js')+'\n'+read('pilot19.js'))

def window_icon():
    import sys
    if sys.platform == 'win32' and not getattr(sys, 'frozen', False):
        import ctypes
        # The managed shortcut has this same identity. Keep pythonw out of the group.
        app_id = ('SessionShelf.Managed.Windows' if Path(__file__).parent.name == 'ui26'
                  else 'SessionShelf.Source.Preview26')
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    return str(Path(__file__).resolve().with_name('shelf.ico'))


def run(private=None, driver=None):
    icon = window_icon()
    import webview
    win=webview.create_window('Session Shelf',html=page(),js_api=Bridge(private),
                              width=1360,height=880,min_size=(860,590),background_color='#f6f7fb')
    webview.start(driver, (win,), gui='edgechromium',private_mode=True,debug=False,icon=icon)
