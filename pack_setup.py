"""Build the standalone Windows installer from a PyInstaller onedir folder."""

import argparse
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity version="23.0.0.0" name="SessionShelf.Setup" type="win32"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security><requestedPrivileges>
      <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
    </requestedPrivileges></security>
  </trustInfo>
</assembly>
"""


def payload_files(folder):
    for entry in sorted(folder.iterdir()):
        metadata = entry.lstat()
        if metadata.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Payload contains a reparse point: {entry}")
        if stat.S_ISDIR(metadata.st_mode):
            yield from payload_files(entry)
        elif stat.S_ISREG(metadata.st_mode):
            yield entry
        else:
            raise ValueError(f"Payload contains an unsupported item: {entry}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = args.payload.absolute()
    output = args.output.absolute()
    if os.name != "nt":
        parser.error("Run this builder on Windows with .NET Framework 4.5 or later.")
    if not payload.is_dir() or not (payload / "SessionShelf.exe").is_file():
        parser.error("The payload must be an onedir folder containing SessionShelf.exe.")
    if payload.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        parser.error("The payload folder must be a real directory.")
    if output.resolve().is_relative_to(payload.resolve()):
        parser.error("The output must be outside the payload folder.")
    framework_root = Path(os.environ["WINDIR"]) / "Microsoft.NET"
    compilers = (
        framework_root / framework / "v4.0.30319" / "csc.exe"
        for framework in ("Framework64", "Framework")
    )
    compiler = next((path for path in compilers if path.is_file()), None)
    if compiler is None:
        parser.error("Could not find the .NET Framework C# compiler.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="session-shelf-setup-", dir=output.parent) as work_dir:
        temp = Path(work_dir)
        archive = temp / "payload.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
            for entry in payload_files(payload):
                bundle.write(entry, entry.relative_to(payload).as_posix())
        manifest = temp / "setup.manifest"
        manifest.write_text(MANIFEST, encoding="utf-8")
        setup = temp / output.name
        subprocess.run(
            [
                str(compiler),
                "/nologo",
                "/target:winexe",
                "/optimize+",
                f"/out:{setup}",
                f"/win32manifest:{manifest}",
                f"/win32icon:{Path(__file__).with_name('shelf.ico').resolve()}",
                f"/resource:{archive},SessionShelf.Payload.zip",
                "/reference:System.IO.Compression.dll,System.Drawing.dll,"
                "System.Windows.Forms.dll,Microsoft.CSharp.dll",
                str(Path(__file__).with_name("Setup.cs").resolve()),
            ],
            check=True,
        )
        os.replace(setup, output)
    print(output)


if __name__ == "__main__":
    main()
