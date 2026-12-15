# Session Shelf

Preview 4 adds **Linha do tempo**. Pick a recurring phrase or type a topic, optionally filter by project, and choose the date order. Select a conversation and click **Seguir este assunto** to explore across providers. Use **Limpar** to start over. Dates describe the available session record, not individual turns.

Explicit links require unique IDs from the same source. Separate lexical suggestions require two or more shared terms and a weighted Jaccard score of at least 0.18 on titles and available request excerpts. Suggestions show the matching words. No transitive guesses, automatic renaming or changes to provider data. Suggestions can miss synonyms and include false matches. Keep personal and corporate catalogs separate.

**Onde parei** shows recent work by project and source without manual pins. Search includes the last available request. Catalogs can optionally supply a string `parent` containing a session ID from the same source and a short string `last`. The previous conversation button follows unambiguous links only. Use one account per catalog. Imported data never asserts live activity. No changes are made to provider sidebars.

Preview 3 adds local disk change tracking. In **Uso do espaço**, choose **Medir pasta** twice for the same folder at different times. Compare matching files or folder totals. Each scan records paths for files of at least 1 MiB, logical sizes, folder totals and disk free space. The last 48 snapshots are private in the user's .session-shelf/growth directory. Do not share them. No scheduler is installed. Scanning a large directory may take a while.

An entry may appear or disappear because of a rename, a size threshold or an access error. Missing entries are never counted as verified deletions. The display limits results to 500 per filter. Logical growth includes hard links and can differ from physical storage consumption. Directory changes do not identify the process responsible.

Preview 2 checks every line of native session files before showing a title. It reports mixed conversation IDs, mismatched UUID filenames, missing readable user turns and files changed during the scan. Catalog imports remain metadata only. Successful inspection does not prove full recovery. Scanning a large selection can take time.

Local preview for Windows 11, tested with Python and Tk. No release license has been selected. This source archive contains fictional examples only.

## Desktop

Extract to a new folder and run from that folder with Python 3.12 or later.

    python -B desktop.py

Start with example.jsonl. Search titles and projects, switch to one result per project, or open native session files from one account. Use the project tab to organize directories. The review tab lists possible leftovers in a selected folder by modification date and name. A scan may take time and miss inaccessible files. The cache tool has separate controls. Read [CLEANUP.md](CLEANUP.md) and [SECURITY.md](SECURITY.md) before using them.

For encrypted storage, select an official restic executable and an empty local folder or an existing compatible repository. Save one JSONL file per operation. Verification reads the entire file into memory. Restore to a fresh directory and compare before relying on the backup. A catalog only contains metadata unless you explicitly save the underlying transcript. This preview does not install a scheduler, synchronize accounts, change native sidebars or include any private desktop integrations.

To verify the package, set SHELF_RESTIC to the full path of a trusted restic executable for the optional recovery test, then run

    python -B -m unittest discover
    python -B desktop.py --smoke

## Project organizer

Use Python 3.12+ on Windows. Keep the configuration and generated catalog in a private directory outside this source tree. With a test root such as D:/Demo, create the five directories Corporativo, Pessoal, Infraestrutura, Laboratorio and Arquivo. Save the following fictional example as policy.json.

    {"root":"D:/Demo","legacy":[]}

    python -I -B projects.py D:/Private/policy.json audit
    python -I -B projects.py D:/Private/policy.json new Pessoal demo-one

The audit writes catalog.json beside the policy. It checks only registered paths and the first two levels of the root. Register existing folders as objects with name, path, kind (principal or vinculada) and category. Use actual paths for agents. Explorer shortcuts are navigation aids only. Arquivo is reserved for references. The creator makes a directory and README, rejects name collisions and skips automatic migration. If creation is interrupted, inspect the directory and lock before retrying. No background service or system-wide enforcement is included here.

## Command line

Run from this folder with the fictional catalog.

    python shelf.py example.jsonl --latest
    python shelf.py example.jsonl irrigacao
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
