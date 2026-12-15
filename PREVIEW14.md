# Preview 14 · Private Windows pilot

Download **SessionShelf-Setup-14.exe** from the private release. Verify the SHA-256 digest against the release notes. The installer is unsigned. Stop if your organization or Windows blocks it. Do not disable security controls. Windows 11 x64, .NET Framework and Microsoft Edge WebView2 Runtime are required. The app bundles Python. No administrator, terminal or AI login is needed.

## First run

1. Start **Session Shelf 14 Guided Tour** to practice with fictional sessions. Start **Session Shelf 14** for your actual workspace. You can revisit **Setup** at any time. Existing installations may open on Overview.
2. **Computers** lists saved reports. Select **Scan this computer** to refresh the local metadata report. Optional Linux pairing lists literal aliases already present in your OpenSSH configuration. Only select a machine and SSH configuration you trust. It requires noninteractive SSH, a previously verified host key and Python 3.12+ on Linux. Authentication setup is external. No SSH server is installed. The current Windows computer remains the coordinator.
3. **Drives** selects inventory scope. Traversing eligible local fixed drives requires a separate action in Assessment. **Profiles** lets you select any combination of detected tools and profiles. Inventory-only formats have no message reader. Opting to review messages merely shows a separate Read sessions button on supported saved profiles.
4. **Folders** records an optional project folder and up to two accessible local repository folders. Keep them separate. Use a separate drive and an independent off-site copy. The review action **Use this folder** asks before creating missing category folders. **Backups** lets you choose a saved destination again. Actual backup requires an independently verified Restic executable and your own password. A destination entry proves neither capacity nor recovery.
5. **Routine** sets a preferred hour and the minimum inactivity for Shelf archive suggestions. Seven days is the floor. Backup, quarantine, native archiving and moving the dashboard are planning choices only. **Review** shows the entire scope. Saving replaces the plan, including the scope of any existing scheduled reports. It starts no task and never grants access to message text.
6. Optional daily source reports require the separate **Daily assessment → Enable daily** action. They run while signed in, not as a service. Select a detected non-cloud source per device. Activity shows partial results, failures and pause controls. Do not enable duplicate tasks in other versions. Resetting setup keeps reports and pairing. Disable the task separately in Activity. Disconnecting a device leaves historical reports.

## Quarantine verification

The desktop quarantine preview reads eligible file contents locally to calculate SHA-256 fingerprints. Confirmation compares them again under an exclusive handle. A same-size rewrite with matching timestamps is skipped. The plan remains in memory for ten minutes. This check applies to the preview-based desktop flow. Legacy unattended cleanup uses separate rules.

## Rollback and privacy

This is a separate per-user application directory under %LOCALAPPDATA%\SessionShelf\Preview14. Older application folders stay in place. Versions share data under %USERPROFILE%\.session-shelf. Metadata includes local paths, device names and settings and is not encrypted by Shelf. Keep it private. A previous client may ignore the new settings. Recheck the saved plan after switching versions.

To remove the preview, disable its daily task from Activity first, close the app and remove its two shortcuts and only the Preview14 application folder after checking its contents. Keep the shared data directory, quarantine and backup repositories. Do not replace modified installations in place. No automatic updates or external alerts are provided.

## Build and validation

Use Windows with the .NET Framework C# compiler. In an isolated Python 3.14 environment install requirements.txt and PyInstaller 6.22.3. Run `python build14.py`. The build uses the bundled app's `--check` before embedding it. `SessionShelf-Setup-14.exe --test-install ABSOLUTE_EMPTY_TEMP_PATH` exercises extraction and shortcut creation within a test directory. Never point it at a real installation. Run `python -B -m unittest discover` with SHELF_RESTIC pointing to a trusted Restic executable. The optional headless wizard test additionally needs Playwright and Microsoft Edge.

Independent user acceptance, interactive installation on a different Windows profile, code signing, license review, a complete uninstall experience and live account switching are still pending. Keep this preview private.
