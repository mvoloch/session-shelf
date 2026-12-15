# Disk care for Windows

Local, independent implementation inspired by [Walle](https://github.com/sidharthrajaram/walle/tree/abdfee2314d10356346c392ce4591825e8a2e9a0). No Swift code or assets are bundled. This implements selected ideas from its inventory, eligibility checks, review, protection and recovery workflow. Windows 11 and Python 3.14 tested.

The desktop app uses ~/.session-shelf/disk-care. The standalone command below has its own history, protection settings and quarantine. Run a standalone copy of cleanup.py from a private directory outside your repository. State lives in disk-care beside the file. Archives contain real filenames and potentially sensitive logs, compressed without encryption. Never commit, sync or share this folder. Never point the application at an untrusted state directory.

    python -I -B cleanup.py scan
    python -I -B cleanup.py gui

Scan records a local snapshot. The standalone interface compares sizes with an earlier snapshot and lets you protect or release a rule, clean one group or restore a group without overwriting new files. Its figures are logical bytes. Shared physical storage, filesystem blocks, independent disk activity and metadata affect free space. Missing roots are not observed. This is a targeted inventory of standard locations, not whole disk coverage.

## Operations

* clean moves eligible technical files into individual verified ZIPs. Default thresholds are 7 days for matching desktop logs, browser caches and T3 compilation cache and 3 days for matching Python bytecode with source inside Claude temporary storage. Files must be regular, single linked, at most 128 MiB, within a listed root, not redirected, outside detected Git trees and available for exclusive access. No general temporary folder cleanup. No Git status can authorize removing a project. Active applications may still need to recreate caches.
* daily also expires verified quarantine items after 7 days only if disk-care/retention.json explicitly contains `{"expire_after_days":7}`. Without it, retention is indefinite. Expiration is irreversible. Protected groups are exempt. Restore automatically protects the group. Restore creates new files with fresh timestamps. It does not recreate special filesystem metadata.
* Protect a rule before scheduling unattended cleaning. Stop a scheduled job before manually changing the state. Run only as the ordinary user. Use a local filesystem and a private, trusted profile. No remote model, shell commands, analytics, content classification, Git pruning, database pruning or cloud credentials are needed.

Test with `python -B -m unittest discover`. The test suite uses synthetic data in temporary directories. Never test deletion on live session transcripts.
