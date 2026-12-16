# Preview 27 · Private Windows pilot

**Start here → Home → Find wasted space → Try sample files.** No account required. Look for the two matching notes, then choose **Scan another folder** to review a local folder. Nothing is deleted or uploaded by Disk review. [Pilot checklist](PILOT27.md).

**Home → Daily care → Set up** is optional. Select the work and choose an hour. **Save schedule** lets Windows run Daily care even with Shelf closed, only while you are signed in. The default **Save and run now** keeps checks inside Shelf. Choose **Manage → Turn off** before removing or switching installations.

**Workspace check** ranks cleanup and organization suggestions at startup. Review one recommendation or choose **Organize** or **Clean up** directly. [First visit pilot](PILOT27.md).

Download **SessionShelf-Setup-27.exe** from the private release. Verify the SHA-256 digest against the release notes. The installer is unsigned. Stop if your organization or Windows blocks it. Do not disable security controls. Windows 11 x64, .NET Framework and Microsoft Edge WebView2 Runtime are required. The app bundles Python. No administrator, terminal or AI login is needed.

## Original sidebars

Follow the [disposable-profile pilot](PILOT27.md). **Choose apps** is optional and off by default. A separate confirmation archives selected conversations in the actual apps. No scheduling. Review up to 200 candidates and select up to 20 within three minutes. Only the default Windows Codex profile with supported archive and unarchive commands and local Claude Desktop Code cards with matching transcripts are eligible. Claude uses a local file format that may change. Cloud chats are outside this pilot.

Recovery records in `~/.session-shelf/original-sidebars` include plaintext titles, identifiers, Codex receipts and original Claude card files. Keep this folder private. These records cannot replace transcript backups. Undo is available for unchanged confirmed items in the most recent successful batch only. Verify the sidebar before starting another batch. If a change cannot be verified, stop and inspect the original client.

## Automatic sidebar

Select local T3 or Claude Desktop profiles in **Connectors**, read them and choose **Conversations → Unbloat sidebars → Review rule**. Preview eligible cards and enable the view only if the selection looks right. Shelf rechecks current sources before enabling. It remembers one profile combination on this computer. Reconnecting that combination restores the setting.

The cutoff is strictly more than seven full days or the longer interval selected in Setup. Quiet is a reversible view. Open **Conversations → Quiet**, then star an item to keep it active. Choose **Manage → Turn off** to reverse the filter. Fresh activity restores the card on refresh. Shelf rechecks on connection, refresh and daily while the Sessions view is open and idle. An unavailable source may require reconnecting. Check the file limit and coverage notices.

Only supported local cards with explicit activity evidence qualify. Pins, favorites, active work, unresolved requests, dependencies, copies and uncertain evidence prevent automatic shelving. Terminal files and ChatGPT exports are outside this rule. Quiet never changes the original app or starts a background service. A separately configured managed adapter can report its own native job on this screen.

## Continue a conversation

- **Same app** — select the main card and review its destination. A verified link uses the original client. File imports do not acquire launch privileges.
- **Different app** — select **Continue in another app**. Write a summary and next step. Labels are optional. Review the exact note, copy it and paste it into a new chat only after checking the destination account. This does not transfer messages, files or session state. Credential checks are incomplete. Clipboard history can sync between devices.
- **Copies** — inspect linked records from either card. Portable grouping requires a unique strong T3 binding, matching provider and default profile for Codex or Claude Code. Matching titles alone never establish identity. Hidden, ambiguous or unsupported records may remain separate. Nothing is deleted. A search hit in a linked copy can lead to the main card.
- **Projects** — use the project folder in Setup, then open **Projects → Organize sessions**. Compare the original work folder with a known project or its standard subfolder. A unique title match is weaker evidence when no path is available. Only approve labels you recognize. Use **Undo last batch** to reverse a batch.

## First run

1. Search for a word from a conversation. If asked, check only accounts you recognize. Select **Search selected accounts**. For additional options open **More options → Settings → Advanced settings → Setup**.
2. **Computers** lists saved reports. Select **Scan this computer** to refresh the local metadata report. Optional Linux pairing lists literal aliases already present in your OpenSSH configuration. Only select a machine and SSH configuration you trust. It requires noninteractive SSH, a previously verified host key and Python 3.12+ on Linux. Authentication setup is external. No SSH server is installed. The current Windows computer remains the coordinator.
3. **Drives** selects inventory scope. Traversing eligible local fixed drives requires a separate action in Assessment. **Profiles** lets you select any combination of detected tools and profiles. Inventory-only formats have no message reader. Choose **Review local transcripts later** to allow a separate read action in Connectors.
4. **Folders** records an optional project folder and up to two accessible local repository folders. Keep them separate. Use a separate drive and an independent off-site copy. The review action **Use this folder** asks before creating missing category folders. **Backups** lets you choose a saved destination again. Actual backup requires an independently verified Restic executable and your own password. A destination entry proves neither capacity nor recovery.
5. **Routine** sets a preferred hour and the minimum inactivity for Shelf archive suggestions. Seven days is the floor. Backup, quarantine, native archiving and moving the dashboard are planning choices only. **Review** shows the entire scope. Saving replaces the plan, including the scope of any existing scheduled reports. It starts no task and never reads message text automatically.
6. Optional daily source reports require the separate **Daily assessment → Enable daily** action. They run while signed in, not as a service. Select a detected non-cloud source per device. Activity shows partial results, failures and pause controls. Do not enable duplicate tasks in other versions. Resetting setup keeps reports and pairing. Disable the task separately in Activity. Disconnecting a device leaves historical reports.

## Connectors

Save local profiles in Setup. Open **Connectors**, tick the profiles to combine and choose **Read selected**. Search titles, projects, IDs and excerpts. Use **History** for older records. Enter three or more characters and choose **Search messages** to search up to 120,000 characters per conversation. Folder and T3 searches stop between records after 20 seconds and report omissions. Desktop cards have no message text. Hidden items and automations stay outside message results. Reconnect to refresh. **Disconnect** returns to Home without deleting labels or original files.

| Local source | Available here | Resume |
| --- | --- | --- |
| T3 Default | Local v2 threads and projected messages | Registered T3 Code app and exact environment and thread. Delegated tasks excluded. |
| Claude Desktop | Local Code cards, including Enterprise when detected | None. No reliable profile link in this build. |
| Claude Code and Codex | Local JSONL transcripts | Windows terminal sessions only. Requires the original folder, unique ID and supported native executable. |
| ChatGPT | Choose an extracted conversations.json up to 256 MiB separately. Current branch and text only. | None. No live account connection. |
| Other detected tools and remote computers | Inventory and assessment only | None |

Each connection replaces the view. The folder limit uses modification time and includes skipped files. Files over 128 MiB, redirected paths and unsupported formats may be skipped. T3 projections can be incomplete. Never rely on these previews as a backup.

**Review destination** checks the app and rechecks it on confirmation. A terminal check runs local help. Confirm within 90 seconds. A selected T3 binding blocks direct terminal resume for that ID. A profile directory cannot prove who is signed in. Check the account before continuing. The original application can use network services and update its own data. File imports cannot launch a provider.

## Quarantine verification

The desktop quarantine preview reads eligible file contents locally to calculate SHA-256 fingerprints. Confirmation compares them again under an exclusive handle. A same-size rewrite with matching timestamps is skipped. The plan remains in memory for ten minutes. This check applies to the preview-based desktop flow. Legacy unattended cleanup uses separate rules.

## Rollback and privacy

This is a separate per-user application directory under %LOCALAPPDATA%\SessionShelf\Preview27. Older application folders stay in place. Versions share data under %USERPROFILE%\.session-shelf. Metadata includes local paths, device names and settings and is not encrypted by Shelf. Keep it private. A previous client may ignore the new settings. Recheck the saved plan after switching versions.

For removal, rollback and updates follow [the installer guide](LIFECYCLE.md). Disable daily tasks for that installation before removing it.

## Build and validation

Use Windows with the .NET Framework C# compiler. In an isolated Python 3.14 environment install requirements.txt and PyInstaller 6.22.3. Run `python build27.py`. The build uses the bundled app's `--check` before embedding it. `SessionShelf-Setup-27.exe --test-install ABSOLUTE_EMPTY_TEMP_PATH` exercises extraction and shortcut creation within a test directory. Never point it at a real installation. Run `python -B -m unittest discover` with SHELF_RESTIC pointing to a trusted Restic executable. The optional headless wizard test additionally needs Playwright and Microsoft Edge.

Independent user acceptance, interactive installation on a different Windows profile, code signing, license review, interactive removal testing and live account switching are still pending. Keep this preview private.

## Windows identity

Look for two white and mint conversation bubbles on an indigo tile in Start and in the open window. Reopen older windows after updating. The app, tour and installer use the same multi-size icon. Maintainers can rebuild shelf.ico from the inline vector in shelf.html with Python, Playwright and Edge by running `python make_icon.py`.

## Automatic workspace check

With Daily care off, on startup or Home refresh Shelf reads metadata in known cache and log folders and counts quarantine archives. It does not start a scheduled job, open new chat accounts, compare file contents, extract archives or move files. Only currently loaded conversations contribute project and archive suggestions. Open an account to include it. The sample tour has no disk check.

The quick pass skips protected and one-off rules. It stops at 50,000 entries overall or 20,000 per group, with a two-second time budget checked between filesystem calls. Slow calls can take longer. Partial means some paths were skipped, inaccessible or outside that budget. Choose **Clean up → Scan known folders** for the manual scan, which also measures observation-only folders. Neither scan covers the entire drive.

Recovery comes first when automatic expiration is configured. Next come cache and log groups with at least 100 MB combined, project suggestions, smaller eligible groups, chats without projects and inactive chats. Other recommendations include a folder increase of at least 100 MB between comparable saved measurements. These thresholds only change what is highlighted. Overlapping conversation counts are not added. The largest eligible group is checked again before confirmation. Space already in quarantine is separate from file sizes eligible for review. Quarantine grouping reads archive metadata on request. The check never authorizes deletion.

## Daily care

By default, checks run on open, refresh or connection. Scheduling adds a separate Windows task for this installation. It checks at login and hourly. The first available check at or after your chosen local hour processes the current day. No login, no run. Missed days are not replayed. Activity can pause Daily care. Turn off removes the matching task. The assessment schedule is independent.

For background chat organization, save your profiles first. Shelf checks their identities and permissions before reopening them within your original reading limit. If the saved scope cannot be verified, review your connections before trying again. A changed or partial source can block work. One-time connections are excluded.

Home shows the last result and seven days of counts and sizes, including manual starts of Daily care. File sizes compare originals and newly created archives. They do not measure actual free disk space or subtract restores. If a run fails, Shelf attempts one Windows alert per day. Windows can suppress it. Check **Manage** to verify the task is enabled. If missing, turn off and set up again.

Each part claims its day before changing data. Interrupted work waits until the next day. Avoid running older previews against shared settings. Disable Daily care before uninstalling or changing versions.

* Chat organization waits for the same live profile combination. Only loaded, supported Claude Desktop and T3 cards with reliable activity and date evidence are considered. Both dates must be older than seven full days or the longer Setup interval. Pinned, active, ambiguous, linked, scheduled and Quiet cards are excluded. Up to 50 eligible chats are rechecked and archived in Shelf per run. Use Undo chat archive in Daily care while that batch is latest and visible. Turn off to prevent another archive tomorrow. Original sidebars and project files stay unchanged.
* Cleanup covers one recognized folder on this PC. Only matching technical files at least seven days old qualify. A partial folder scan, more than 100 files or over 64 MiB blocks the batch. Files are checked again individually and verified in local quarantine before removal from their original location. A failure can leave a partially completed batch. Check Clean up and restore the group there. Restoration protects that group. Quarantine still uses disk space. Daily care never expires archives.
* Managed installations keep their separate file routines. File automation is also unavailable when a separate retention file exists. Review managed expiration rules independently. Disabling Daily care leaves independent routines intact.

## Disk review

The standard pass examines up to 200,000 files in one local folder. Large folder mode raises that to 2 million and disables content comparison. Review significant subfolders separately. The scan skips virtual disks, recognized cloud storage, links and Git internals. It only reads a bounded local Git config to compare remote origins. It never runs Git or contacts remotes. Related projects may have local edits or unpublished commits.

A quiet project has a Git or package marker and no observed file modified in the past 60 days. This cannot establish abandonment. Installed packages require node_modules beside a project marker and a recognized lockfile. Test a clean reinstall before considering removal. Loose files use age and name hints. Project and package sizes can overlap.

Optional local SHA-256 comparison considers standalone files of at least 4 KiB, outside recognized projects, with matching sizes and distinct identities. It excludes recognized credentials, databases, archives and hard links. It checks larger files first within 512 files and 256 MiB. The estimate counts measured allocations for extra matching files while keeping the largest allocation in each set. It cannot predict actual free space on shared or compressed storage. Up to 200 findings are displayed. Review is separate from Daily care and never schedules removal.
