"""First-run tour. Only in-memory examples are available through this bridge."""
from workspace import Workspace
from shell_app import page, window_icon


class Tour:
    def __init__(self):
        self._workspace = Workspace()
        self._workspace.tour = True

    def call(self, action, args):
        if action not in ('load', 'edit', 'related', 'read'):
            return dict(ok=False, error='Unavailable in the guided tour')
        return self._workspace.call(action, args)


def run(driver=None):
    icon = window_icon()
    import webview
    window = webview.create_window('Session Shelf - Guided tour', html=page(),
                                  js_api=Tour(), width=1250, height=820, min_size=(860,590))
    webview.start(driver, (window,), gui='edgechromium', private_mode=True, debug=False, icon=icon)


if __name__ == '__main__':
    run()
