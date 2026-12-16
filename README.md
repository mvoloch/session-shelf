# Session Shelf

**Start here → Home → Find wasted space → Try sample files.** No account required. Look for the two matching notes, then choose **Scan another folder** to review a local folder. Nothing is deleted or uploaded by Disk review. [Pilot checklist](PILOT27.md).

**Home → Daily care → Set up** is optional. Select the work and choose an hour. **Save schedule** lets Windows run Daily care even with Shelf closed, only while you are signed in. The default **Save and run now** keeps checks inside Shelf. Choose **Manage → Turn off** before removing or switching installations.

**Workspace check** ranks cleanup and organization suggestions at startup. Review one recommendation or choose **Organize** or **Clean up** directly. [First visit pilot](PILOT27.md).

[Optional original sidebars](PILOT27.md) · Windows pilot for disposable profiles only. Off by default. Confirming an archive changes the selected app.

**First visit? [Start the guided tour](START-HERE.md).** Follow [Preview 27 setup](PREVIEW27.md) to install the standalone Windows 11 build. The tour is isolated from real conversations.

Use [Automatic sidebar](PREVIEW27.md#automatic-sidebar) to preview a reversible recent view. See [Update and removal](LIFECYCLE.md) for the Windows installer.

[Prototype acceptance plan](PROTOTYPE.md) covers proposed workflows, safety checks and release criteria.

Find a conversation, follow a topic across tools and see what is taking up disk space. Start with the [Preview 13 pilot guide](PILOT.md) for assessment, organization, protection, recovery and job history. Preview 7 introduced [Discovery](DISCOVERY.md) for Windows and Linux storage and AI tool metadata. Use **Setup → Profiles** and **Connectors** for local T3, Claude and Codex sessions. Open an extracted ChatGPT export from **Connectors**. See the [support matrix](PREVIEW27.md#connectors) before attempting a resume.

## Windows quick start for the earlier Preview 6 package

1. Extract the entire Windows ZIP into a new folder. Keep the _internal folder next to SessionShelf.exe. This unsigned preview requires Windows 11 x64 and Edge WebView2. No Python installation is required for the Windows ZIP.
2. Launch SessionShelf.exe and choose **Open sessions** then **Choose folder**. Use your own Claude Code projects folder or Codex sessions folder. The dialog shows typical locations. Choose one account at a time. The scan reads JSONL files recursively, up to 5,000 files. You can select individual files or a catalog instead. Reopen the source on each start.
3. Use **Organize sessions** to assign a local project. Confirm any suggested name before saving. **History** includes archived conversations. Technical prompts and duplicate records have separate views. The portable build reads exports and local files. Opening live T3 or provider windows requires an integration and is unavailable on imported data.
4. **Scan for cleanup** measures the computer outside the tour. Review eligible groups and choose **Quarantine** only for groups you understand. **Restore** recovers a group. The portable defaults do not schedule deletion.

## Run from source

Use Windows 11 with Microsoft Edge WebView2 and Python 3.12 or newer. Extract the package into a new folder. Run these commands in PowerShell from that folder.

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -B desktop.py

Choose **Try with examples** to practice searching. Choose **Exit examples** to return to Home. Use **Open a local file** to load a catalog. Keep separate accounts in separate catalogs.

## Find your work

Home lists active conversations by last recorded activity. Conversations supports project and source filters. History excludes hidden items. Open Hidden to bring one back. Imported records cannot claim a live connection. The portable build saves edits to ~/.session-shelf/labels.sqlite, keyed by input path, provider and session ID. Treat these unencrypted labels as private. Moving the input file changes its identity. Refresh updates disk readings but does not reimport files.

Timeline groups sessions by local day. Dates describe session records, not individual messages. Catalogs may supply a last request excerpt in last and a parent session ID in parent. Explicit links require unique IDs from the same source. Similar results use at least two shared terms and a weighted Jaccard score of at least 0.18 on titles and available request excerpts. Suggestions can miss synonyms or be wrong. Opening a match shows the available preview, up to 120,000 characters.

## Maintenance

In Storage, use Measure folder twice on the same folder at different times. Folder totals and logical file sizes can differ from disk consumption because of hard links or compression. File listings start at 1 MiB. A missing entry can reflect a rename, a threshold or an access error. The last 48 samples in ~/.session-shelf/growth contain private paths.

File review is read-only. Cleanup uses explicit rules and a quarantine. Read [the cleanup policy](CLEANUP.md) before using it. Setup installs no tasks. The optional Windows scheduler requires explicit installation.

Backups requires a trusted Windows Restic executable. Choose a local repository and either a folder or a single JSONL file. Store the password separately. Restore into a fresh directory and verify the content. A catalog alone cannot recover original messages. Use only trusted input files and repositories. Keep private data outside this source tree.

## Verify

Set SHELF_RESTIC to an absolute Restic executable path for the optional recovery test.

    python -B -m unittest discover

## Project organizer

Use Python 3.12+ on Windows. Keep the configuration and generated catalog in a private directory outside this source tree. With a test root such as D:/Demo, create the five directories Work, Personal, Infrastructure, Lab and Archive. Save the following fictional example as policy.json.

    {"root":"D:/Demo","legacy":[]}

    python -I -B projects.py D:/Private/policy.json audit
    python -I -B projects.py D:/Private/policy.json new Personal demo-one

The audit writes catalog.json beside the policy. It checks only registered paths and the first two levels of the root. Register existing folders as objects with name, path, kind (principal or vinculada) and category. Use actual paths for agents. Explorer shortcuts are navigation aids only. Archive is reserved for references. The creator makes a directory and README, rejects name collisions and skips automatic migration. If creation is interrupted, inspect the directory and lock before retrying. No background service or system-wide enforcement is included here.

## Command line

Run from this folder with the fictional catalog.

    python shelf.py example.jsonl --latest
    python shelf.py example.jsonl irrigation
    python -m unittest

For an experimental read-only preview of uncompressed Codex and Claude Code JSONL transcripts, pass explicit files from one account. The first user text (up to 100 characters) and the folder name can contain sensitive information. Output stays in your terminal unless redirected. File modification time is a proxy, folder names can collide, and unsupported inputs may be skipped with a warning. Use only trusted local paths.

    python native.py path/to/session.jsonl --query garden

Each UTF-8 JSON line needs source, id, title, project and date (ISO format, same time zone). Use one account per catalog. The input is explicit. The tool does not discover applications, send data, move conversations or modify any sidebar. It prints metadata to your terminal. Keep real catalogs outside this folder and never submit real conversation files in bug reports.

Matching uses provider and session ID, with support for T3 imports of Claude and Codex UUIDs. Newest records win. The latest view shows one match per project. Project names are case and accent insensitive. Use unique project names. This is a viewing preference, never a basis for deleting data.

## Contributing

Use synthetic fixtures. Include tests for ambiguous identifiers, absent projects and account separation. Future work includes more source adapters and a project sidebar. The example is a starting point for evaluation, with no published release or license selected yet.

## Repeated sessions

Run `python series.py PATH` on a trusted Claude Desktop session metadata folder to preview recurring tasks. The preview groups records by parent folder and explicit schedule identifier. It excludes starred runs, manual follow-ups, recent activity and the latest run in each group. No network, model calls, or edits. File names and titles are private. Do not post the output.

## Offline discovery components

`local_search.py` ranks supplied session summaries with the multilingual MiniLM model. It stores vectors and digests in a private SQLite cache. Treat vectors as sensitive data. Tests for routing and title filtering require no downloads. To use retrieval, supply NumPy, ONNX Runtime and tokenizers plus the quantized model and tokenizer from [Xenova](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900). No model or third-party applications are redistributed.

`routes.py` is a desktop routing adapter. Claude destinations require a separately registered local opener and matching account metadata. Codex requires its desktop URL handler. The private Windows front end and user configuration live outside this repository.
