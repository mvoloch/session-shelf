# Discovery · Preview 7

## Start here

Use the earlier Python setup in README.md and run desktop.py. Open **Discovery** in the sidebar or **Discover devices** in Overview. This preview has no new executable.

1. Choose **Scan this computer**. Check the computer name, capture time and coverage warnings. Scanning creates a private metadata report. It does not read transcript content. Existing connected integrations may already load history separately.
2. Select computers. The local computer and any remote reports are independent. A remote report is a dated snapshot, not a heartbeat.
3. Choose volumes in Storage. Measured means a capacity reading, not a file scan or an estimate of recoverable space. Listed means the mount was identified without measuring its capacity. Multiple mount paths to the same filesystem are grouped where identifiable. Do not sum partitions as if they were independent backup disks.
4. Choose any combination in Tools & profiles. Locations are evidence of data directories, not proof of software installation, active subscriptions, account identity or readable messages. Missing optional directories are omitted. Blocked locations remain unavailable. For custom inputs use Open sessions.
5. Review and save. This replaces the report-only plan and has no effect on existing jobs, retention, backup or deletion. Changes to reports may require reviewing the selection again. In the portable workspace only, Read sessions separately asks to read one selected, currently detected local Claude Code or Codex transcript directory. No remote reading is enabled. Opening a source replaces the session view.

## Command line

From the source folder, using Python 3.12+ and a standard user account, run these commands as needed.

    python -B discovery.py scan
    python -B discovery.py scan --peer ALIAS
    python -B discovery.py setup
    python -B discovery.py status

The optional peer command uses your existing trusted OpenSSH configuration. Replace ALIAS with a known Linux host alias with a previously verified host key, noninteractive access and Python 3.12+ installed as python3. It runs the three bundled Python modules in memory on that machine with bytecode writes disabled. Review the source first. No agent, permanent service, firewall change or incoming port is required. No credentials are accepted by the wizard. A failed connection leaves the previous report in place. Use Reload reports after a command-line scan. CLI setup starts with saved reports or captures the local machine if no reports exist. A positive answer to the final question replaces the whole saved selection.

The scan command prints counts only. Detailed reports and plan.json are stored under ~/.session-shelf/discovery on the coordinating computer. Hostnames, paths and profile names are sensitive. This folder is not encrypted by Shelf. Keep it outside version control, support bundles and public reports. To exclude a device, uncheck it and save the new scope. This does not erase its last snapshot or revoke OS-level SSH access.

## Coverage boundaries

- Windows uses volume identifiers and logical drives. Some fixed volumes have no drive letter. A Google Drive virtual drive recognized by its volume label is listed separately. Other virtual or USB disks may appear fixed. No estimates of physical bytes are derived here.
- Linux reads mount and block metadata. System-disk partitions can be measured even when the system boots over USB. Other USB media and network mounts are listed. Pseudo filesystems, application overlays and Snap images are omitted. Unmounted physical disks are flagged when detectable. No mounting, virtual machine inspection, cloud hydration or directory tree scan is requested.
- Device IDs are derived locally from the OS machine identity and user home. A hostname fallback, renamed paths, cloned machine IDs or missing filesystem UUIDs can affect matching. Selections are per device and never authorize file actions.
- Desktop discovery is for Windows. Linux is tested as a metadata peer. There is no arbitrary network discovery, automatic pairing, online synchronization, independent account authentication or assessment of individual files in this step.
- Scan and reload discard unsaved changes. Use one editor at a time. A newer capture blocks saving a selection made against an older report.
