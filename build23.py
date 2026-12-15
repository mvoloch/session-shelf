"""Build a standalone Windows folder and its private per-user installer."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DATA = ('shelf.html shelf.js operations.js onboarding.js library.js continuity.js sidebar.js originals.js pilot19.js PILOT23.md LIFECYCLE.md shelf.css shelf.ico sources.py volumes.py '
        'discovery.py assessment.py survey.py START-HERE.md PREVIEW23.md PILOT.md').split()


def main():
    if sys.platform != 'win32':
        raise SystemExit('Build on Windows.')
    args = [sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onedir',
            '--name','SessionShelf','--specpath','build','--exclude-module','tkinter',
            '--icon',str(ROOT/'shelf.ico'),'--noupx','--log-level','WARN']
    for name in DATA:
        args.extend(['--add-data',str(ROOT/name)+';.'])
    subprocess.run([*args,str(ROOT/'desktop.py')],cwd=ROOT,check=True)
    subprocess.run([ROOT/'dist/SessionShelf/SessionShelf.exe','--check'],check=True,timeout=60)
    subprocess.run([sys.executable,'pack_setup.py','dist/SessionShelf',
                    'dist/SessionShelf-Setup-23.exe'],check=True,cwd=ROOT)


if __name__=='__main__':
    main()
