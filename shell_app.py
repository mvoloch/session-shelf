"""Windows desktop shell. Only bundled markup is loaded."""
from pathlib import Path
from workspace import Workspace

class Bridge:
    def __init__(self, private):
        self._service = Workspace(private)

    def call(self, action, args):
        return self._service.call(action, args)

def page():
    def read(name):
        return Path(__file__).with_name(name).read_text(encoding='utf8')
    return read('shelf.html').replace('/*STYLE*/',read('shelf.css')).replace('/*SCRIPT*/',read('shelf.js')+'\n'+read('operations.js')+'\n'+read('onboarding.js')+'\n'+read('library.js')+'\n'+read('continuity.js')+'\n'+read('sidebar.js')+'\n'+read('originals.js')+'\n'+read('pilot19.js'))

def run(private=None, driver=None):
    import webview
    win=webview.create_window('Session Shelf',html=page(),js_api=Bridge(private),
                              width=1360,height=880,min_size=(860,590),background_color='#f6f7fb')
    webview.start(driver, (win,), gui='edgechromium',private_mode=True,debug=False)
