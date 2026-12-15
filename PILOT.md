# Session Shelf · Preview 13

Private technical pilot. The desktop runs from source on Windows 11. No hosted service, language model, paid account or installer is required. Use fictional data in a disposable profile for acceptance testing. The maintenance tools see real files even with sample conversations.

## First run

1. Follow **Run from source** in [README](README.md). Open **Discovery**. Scan this computer, choose drives, tools and profiles, then save the plan. The dashboard computer is the coordinator. To use another coordinator, install the source there and configure it separately.
2. For a trusted Linux computer with Python 3.12 or later, first verify its SSH host key and configure a noninteractive alias outside Shelf. Run `python -B jobs.py pair --peer ALIAS` on the coordinator. Reload Discovery and save both devices in the plan. Pairing remembers an alias and permits subsequent metadata reads. To disconnect, use Activity or `python -B jobs.py forget --peer ALIAS`. Remove it from the plan as well. Saved reports and system SSH access remain.
3. Open **Assessment**. **Assess sources** refreshes selected source metadata across paired computers. **Scan selected local drives** also walks selected fixed drives here. Use the command below to inspect a selected peer's fixed drives. For one local directory use **Inspect folder**. Only **Compare file contents** reads file bytes for duplicate comparison. Check the counts and skipped paths. Scans may block the desktop until they finish.
4. In Discovery, reopen a saved transcript selection with **Read sessions**, or use **Open sessions**. Select a single account each time. This replaces the visible import. Labels persist when the same paths and IDs are reopened. Check **History** for older conversations. Activity notes and automated runs remain separate. The portable version never launches imported sessions in a native client.
5. Open **Projects** and set a project root in a disposable folder. **Organize sessions** shows candidate assignments with evidence. Select up to 200. Undo the most recent eligible batch from the same dialog. **Inactive** requires a reliable activity timestamp older than 168 hours. Imported metadata can supply an ISO timestamp with offset as `last_activity`. A file date alone is insufficient. Shelving affects only Shelf. Review ambiguous matches manually. **Check Git copies** inspects a trusted folder and immediate children. Matching origins and local branch references cannot establish whether all work is published.
6. Open **Backups** and **Check backup space**. Choose an idle source folder and a prospective destination. Treat the figures as a planning aid. Allow room for a temporary plaintext copy and verification. Use separate trusted storage, protect the recovery key separately and keep an independent off-site or disconnected copy. Avoid cloud placeholder trees and review secrets before capture.
7. Choose **Protect folder**, enter the password twice and select a trusted Restic executable, an empty dedicated repository folder or an existing Shelf repository, then the source. **Recover folder** lists verified folder snapshots. Select one, reselect the same repository and choose a parent folder for a new recovery directory. Verify the result independently. Any exclusion makes the copy partial. Retain originals even after verification. The older single-file backup workflow uses a different format.
8. **Cleanup** uses [narrow rules](CLEANUP.md). Preview counts and sample paths before confirmation. The preview expires after ten minutes and cannot be reused. A changed file is skipped. Restore from quarantine without overwriting existing files. Free-space changes include concurrent disk activity. Never test this against a real user's files. No automatic purge is enabled by setup.
9. **Activity** shows attempts, errors, partial readings and verified backup details, including repository and snapshot references. Review failures here. The scheduler is optional and only assesses metadata. Pause stops new jobs in this coordinator. It cannot interrupt a file operation in progress or stop external scripts.

## Command line

Run from the source directory. Replace uppercase placeholders. Commands that read files or change settings are separate, optional steps.

    python -B discovery.py scan
    python -B jobs.py pair --peer ALIAS
    python -B discovery.py setup
    python -B jobs.py run
    python -B survey.py --include-volumes
    python -B survey.py --peer ALIAS --include-volumes
    python -B survey.py --folder "ABSOLUTE_PATH" --compare
    python -B recovery.py save
    python -B recovery.py list
    python -B recovery.py restore
    python -B jobs.py status

The interactive backup command supports multiple destinations. Each copy is checked separately. Paths alone cannot establish independent failure domains. No passwords are saved in Shelf settings. The local Restic process receives its password through its environment. Use a trusted computer and trusted repositories. Never upload reports or job databases. They can contain sensitive names, paths and device identifiers.

For optional Windows scheduling, preview the task first. Enable a local hour from 0 to 23 in Activity or the CLI. Explicit installation is required.

    python -B scheduler.py install
    python -B scheduler.py install --apply
    python -B scheduler.py status
    python -B jobs.py enable --hour 9
    python -B jobs.py pause
    python -B jobs.py resume
    python -B jobs.py disable
    python -B scheduler.py remove --apply

The task checks hourly and at sign-in while logged in. Missed work can catch up later that day. Offline or failed device attempts can retry on the next tick. Permanent exclusions remain partial without repeated hourly scans. Re-scan and save again if the inventory changes. Disable and remove the task before relocating the source. No scheduled backups, external alerts, hosted processing or automatic project deletion are supplied by this scheduler.

## Compatibility and boundaries

| Component | Tested scope | Outstanding |
| --- | --- | --- |
| Windows 11 | Desktop, local metadata, temporary-home tests, synthetic quarantine and restore | Fresh independent user, real scheduled task lifecycle |
| Linux peer | SSH metadata and two-way synthetic Restic recovery | Native desktop, ongoing replication and offline queue |
| Claude Code and Codex | Fictional JSONL imports, labels, search and blocked unsafe launch | Independent live account switching |
| T3 and Claude Desktop | Private adapter only, routing checks before OS launch | Public connector and live wrong-account checks |
| Antigravity and other detected tools | Inventory where known paths exist | Transcript and resume support require format-specific tests |
| Folder snapshots | Regular file bytes, relative paths and directory layout | Live databases, permissions, alternate streams, interrupted-job cleanup and full application state |
| Drive assessment | Mounted metadata, bounded traversal, hard-link accounting where available | Unmounted devices, full capacity reconciliation, shared blocks and physical topology |

A report keeps the latest reading per device or selected folder. The default walk stops at 200,000 files. Comparison is limited to 512 files and 64 MiB of reads. Matching hashes are evidence of equal contents only. Links, mounts, known cloud placeholders and virtual machine paths are excluded. Names and attributes cannot identify every secret, sync provider or virtual disk. Only choose trusted roots. A failed scan may leave an older report visible. Always check its date and Activity.

Shelf stores discovery, reports and job metadata under `~/.session-shelf`. The portable workspace stores annotations there too. These files are local and unencrypted. Use separate OS accounts for isolation. A project label is not a global project identity. Paths and device identifiers can change. No destructive decision may rely on matching labels or paths.

## Independent pilot protocol

First set `SHELF_RESTIC` to a verified absolute executable path. Run in a disposable environment.

    python -B pilot.py
    python -B -m unittest discover
    python -B lab_restore.py --peer ALIAS --restic "ABSOLUTE_RESTIC_PATH"

The last command requires a trusted Linux peer with Restic. It exchanges only synthetic temporary repositories and ephemeral test credentials through SSH. Inspect skipped tests. Passing automation does not establish human usability.

Have a new participant perform steps 1–9 without coaching. Use two fictional profiles with the same project name, a second computer, missing media, a locked file, a wrong password and a disconnected peer. Record task completion, elapsed time, peak memory, CPU, misleading suggestions, wrong destinations, skipped paths, independent file hashes, restore failures and measured space before and after. Check that a changed candidate remains untouched and that disconnection preserves the last reading. Do not collect real transcripts or identifiers.

Stop on any wrong client or account, protected-file change, unexplained omission, overwrite, or incomplete recovery of the controlled set. Test live native integrations separately with explicit consent. Record unsupported actions as gaps. The release gate in [PROTOTYPE.md](PROTOTYPE.md) remains open pending independent results, security and license review, accessibility, uninstall and rollback checks and explicit publication approval.
