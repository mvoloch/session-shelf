"""Per-user, side-by-side Windows installer for the private pilot."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

SOURCE = Path(__file__).resolve().parent
FILES = """assessment.py batches.py cleanup.py connections.py desktop.py discovery.py
growth.py jobs.py maintenance.py native.py operations.js operations.py organization.py
projects.py protection.py recovery.py repo_inspect.py review.py scheduler.py shelf.css
shelf.html shelf.js shelf.py shell_app.py sources.py survey.py timeline.py tour.py shelf.ico
vault.py volumes.py workspace.py setup_ui.py setup_flow.py setup_peer.py onboarding.js library.js continuity.js sidebar.js originals.js pilot19.js PILOT27.md LIFECYCLE.md chat_export.py cli_resume.py t3library.py connectors.py handoff.py copy_groups.py sidebar.py originals.py lab19.py check_codex19.py quick22.py checkup.py daily.py background.py space_review.py codex_sidebar.py claude_sidebar.py PREVIEW27.md requirements.txt START-HERE.md PILOT.md""".split()
SHORTCUTS = r"""
$ErrorActionPreference='Stop'
$menu=[Environment]::GetFolderPath('Programs')
$shell=New-Object -ComObject WScript.Shell
foreach($name in @('Tour','Workspace')){
  $file=Join-Path $menu ("Session Shelf 27 Source - "+$name+".lnk")
  $entry=if($name -eq 'Tour'){'tour.py'}else{'desktop.py'}
  $argsLine='-E -s -B "' + (Join-Path $env:SHELF_INSTALL $entry) + '"'
  $shortcut=$shell.CreateShortcut($file)
  if((Test-Path -LiteralPath $file) -and ($shortcut.TargetPath -ne $env:SHELF_PYTHON -or $shortcut.Arguments -ne $argsLine)){
    throw 'Existing shortcut points to a different installation.'
  }
  $shortcut.TargetPath=$env:SHELF_PYTHON
  $shortcut.WorkingDirectory=$env:SHELF_INSTALL
  $shortcut.Arguments=$argsLine
  $shortcut.IconLocation=(Join-Path $env:SHELF_INSTALL 'shelf.ico') + ',0'
  $shortcut.Save()
  if($shell.CreateShortcut($file).Arguments -ne $argsLine){throw 'Could not verify shortcut.'}
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check prerequisites only')
    parser.add_argument('--no-launch', action='store_true')
    parser.add_argument('--no-shortcuts', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'win32' or sys.getwindowsversion().build < 22000:
        raise SystemExit('Use Windows 11 for this preview.')
    if not (3,12) <= sys.version_info[:2] <= (3,14):
        raise SystemExit('Use Python 3.12 to 3.14.')
    for name in FILES:
        if not (SOURCE / name).is_file():
            raise SystemExit('Extract the entire ZIP first. Missing ' + name)
    import winreg
    detected = False
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(hive, r'Software\Microsoft\EdgeUpdate\Clients', 0,
                                    winreg.KEY_READ | view) as clients:
                    for i in range(winreg.QueryInfoKey(clients)[0]):
                        try:
                            with winreg.OpenKey(clients, winreg.EnumKey(clients, i)) as app:
                                if 'webview2' in winreg.QueryValueEx(app, 'name')[0].lower():
                                    detected = winreg.QueryValueEx(app, 'pv')[0] != '0.0.0.0' or detected
                        except OSError:
                            continue
            except OSError:
                continue
    if not detected:
        raise SystemExit('Install Microsoft Edge WebView2 Runtime from https://developer.microsoft.com/microsoft-edge/webview2/')
    print('Prerequisites found. This preview uses an isolated Python environment.', flush=True)
    if args.check:
        return
    root = Path(os.environ['LOCALAPPDATA']) / 'SessionShelf' / 'Preview27Source'
    if not root.is_absolute() or root.resolve() != root or root == SOURCE:
        raise SystemExit('Choose a local, unredirected installation folder.')
    root.mkdir(parents=True, exist_ok=True)
    marker = root / '.shelf27source'
    if not marker.is_file():
        if any(root.iterdir()):
            raise SystemExit('Destination is not empty. No files were replaced.')
        marker.write_text('private-preview-27-source')
    if marker.read_text() != 'private-preview-27-source':
        raise SystemExit('Unrecognized installation.')
    for name in FILES + ['runtime']:
        dest = root / name
        if dest.resolve() != dest or (name != 'runtime' and dest.exists() and
                                     dest.read_bytes() != (SOURCE / name).read_bytes()):
            raise SystemExit('Existing installation differs. No files were replaced. Check ' + name)
    for name in FILES:
        if not (root / name).exists():
            shutil.copyfile(SOURCE / name, root / name)
    venv.EnvBuilder(with_pip=True).create(root / 'runtime')
    python = root / 'runtime' / 'Scripts' / 'python.exe'
    pythonw = python.with_name('pythonw.exe')
    subprocess.run([python, '-I', '-m', 'pip', 'install', '--disable-pip-version-check',
                    '-r', root / 'requirements.txt'], check=True, cwd=root)
    subprocess.run([python, '-E', '-s', '-B', '-c',
                    'import desktop, tour, webview; assert tour.Tour().call("load", {})["value"]["tour"]'],
                   cwd=root, check=True)
    if not args.no_shortcuts:
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-Command', SHORTCUTS],
                       env=dict(os.environ, SHELF_INSTALL=str(root), SHELF_PYTHON=str(pythonw)),
                       check=True, cwd=root)
    print('Session Shelf 27 Source is installed.', flush=True)
    if not args.no_launch:
        subprocess.Popen([pythonw, '-E', '-s', '-B', root / 'tour.py'], cwd=root)


if __name__ == '__main__':
    main()
