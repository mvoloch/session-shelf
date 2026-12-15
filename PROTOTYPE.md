# Session Shelf · Prototype acceptance plan

Status: proposed product scope, based on source revision 696f5a0. No deployment or publication implied.

## What must be true

A new user can connect their devices and profiles, understand disk growth, find and resume the correct conversation, recover a project on another machine and reclaim measured space without exposing another account or losing work. The same workflow must work without a paid model, a central service or a developer operating the product.

## Evidence and gaps

| Current evidence | Missing proof |
| --- | --- |
| workspace.py loads examples or selected files and folders. Labels persist in a local database. | Discover and reconnect multiple sources after restart. Prevent identity collisions across devices and accounts. |
| connections.py understands strong T3 references. Native launch, activity notes and daily tasks rely on a private adapter. | A documented connector contract and an independent test switching between two actual conversations per supported profile. |
| growth.py compares readings for matching roots. review.py lists candidates. cleanup.py applies narrow rules. | Complete volume coverage ledger, physical allocation and shared-file accounting, explainable assessments and verification of actual reclaimed space. |
| vault.py saves one JSONL file with Restic and checks a readback. The private installation has separate backup scripts. | Consistent snapshots of complete sources, destination policies, recoverable keys, independent restores and reliable alerts. |
| Project creation, label editing, history filters and topic matching exist. | Stable project identities across renames and machines, bulk review with undo, persistent source configuration and verified automatic maintenance. |

## Delivery order and exit tests

### 1. Setup and inventory, read only

Build a shared configuration engine for an English wizard and a scriptable command line. Proposed commands below describe the contract, not commands already installed. Both interfaces use the same versioned plan. Store credential references only. Offer preview, export with redaction, edit, disable and reset. No standing administrator access.

| Setup question | Default and effect |
| --- | --- |
| Which computers belong here? | This computer only. Pair a second trusted machine explicitly, label it and allow revocation. |
| Where should Shelf run? | Scan locally on each device. Keep the dashboard here or choose a user-controlled coordinator. Queue changes while disconnected. |
| Which volumes should we inspect? | List local, removable, network and cloud-backed storage. Ask before traversing network shares or removable media. Never hydrate online-only files for inventory. |
| Which tools and accounts should we include? | Detect paths first. Let the user select any subset, separate work and personal data, and add custom folders. Show unsupported sources. |
| What can Shelf read? | Metadata first. Request separate permission for message text, indexing, remote processing and cross-device visibility. |
| How should projects and sessions be organized? | Choose roots by profile, existing aliases and exclusions. Show proposed links before changes. |
| What should be protected or backed up? | Show unique history, attachments, configs, databases and unpublished work separately. Never silently include credentials or protected data. |
| Where should each backup go? | Recommend destinations based on capacity, device independence, access policy and availability. Require a recovery-key plan. |
| When should jobs run? | Offer a daily local-time run, catch-up after missed runs, destination retries and test alerts. Show storage cost and retention before enabling. |
| What can run automatically? | Start in report-only mode. Opt in separately to archive, quarantine, expiration and backup. |

Proposed flow: `setup → discover → inspect → plan → protect → verify → apply → audit → restore`. Each step emits a versioned result. Applying a plan checks its scope, age, file identities, approvals and current locks again. Repeating a completed job must not repeat changes.

Inventory records machine ID, volume identity, mount aliases, profile, source, timestamps, scan version, coverage and errors. Count physical allocation separately from logical file length. Deduplicate hard links and mounted aliases. Account for compressed and sparse files, shared storage and cloud placeholders. Treat inaccessible and offline space as unknown. Reconcile volume totals against free space with an explicit unexplained remainder. Exclude backup destinations from recursive backup. Never traverse virtual machine contents.

Exit test: a clean Windows profile with one tool, then Windows and Linux with multiple accounts, a disconnected disk, a network share, a cloud placeholder, a denied path and the same drive under a different letter. Repeated discovery produces stable identities and zero source writes. No silent omissions.

### 2. Connectors, identity and organization

Separate the application storing a conversation from the model answering it. Each connector declares discovery, incremental read, search, resume, rename, archive, undo, backup and restore capabilities by version. Unsupported actions show a reason. Start with Claude Code/Desktop, Codex and T3. Treat Antigravity and ChatGPT exports as separate formats pending compatibility tests. Support generic imports. Never infer live ChatGPT access from Codex.

Keep per-profile indexes. Combine records only with confirmed provider and application identifiers. Preserve the owning client and exact working directory. Notes, automated runs, imports and backups stay separately searchable. No fallback to a different client. Show the evidence for project suggestions and allow batch acceptance, correction and undo. Preserve worktrees and previous paths. Detect clones using repository metadata, local changes, ignored files, untracked files and unpublished commits.

Exit test: find an old topic, open the right conversation from a different one, return after restart and restore a sidebar item. Test duplicate titles across profiles, ambiguous links, deleted sources, a running job and interrupted sessions. Daily sidebar archiving is opt-in, strictly over 168 hours since the latest reliable activity. Protect pinned, live, pending, ambiguous and dependent work. Missing timestamps block automatic action. Test both sides of the boundary. A project idle for 60 days is a review candidate only.

### 3. Explain every proposed action

| Decision | Evidence needed | Permitted action |
| --- | --- | --- |
| Protected | VM, source history, active dependency, credentials, uncertain ownership or insufficient access | Leave untouched and explain |
| Review | Apparent orphan, clone, old project, dump or duplicate | Show evidence, owner and unresolved checks |
| Online only | Provider confirms synchronization, retrieval and no offline dependency | Offer provider-supported release of local storage with approval |
| Archive | Complete manifest, no active dependency and verified independent recoveries | Offer reversible relocation and a searchable locator |
| Regenerable | Strict versioned rule, known location, safe type, inactivity and no lock or redirection | Preview and quarantine with restore before opted-in expiry |

A model may propose labels or explanations. A deterministic policy decides eligibility. A matching name, age, Git remote or similarity score never authorizes deletion. Show per-item rationale, expected bytes, uncertainty, dependencies, destination, undo and expiration. Subtract quarantine and local backup overhead. Report measured free-space change separately from attributable bytes.

Exit test: dry-run a fixture containing unique photos inside temp folders, databases in use, a dirty worktree, linked files, online-only files and eligible caches. Zero protected moves. Modify a file after preview and verify the plan refuses it.

### 4. Protect, recover and maintain

Create a backup manifest per device and profile with source-relative paths, hashes, sizes, timestamps, application version and snapshot IDs. Use consistent database exports including pending writes. Preserve required project dependencies. Identify machine-bound secrets and document independent recovery requirements. Keep keys separate. Git is useful for code history. A synced folder alone cannot establish recoverability.

Before retiring unique originals require two verified independent recovery copies, one off-device and one off-site or isolated, plus an explicit approved plan. Restore to an empty location, compare the entire candidate manifest and open the recovered content. A sample restore is a recurring health check only. Keep a small searchable locator even while storage is disconnected. Do not claim the drive is current until replication and readback succeed.

Dashboard actions: Connect device, Scan all selected drives, Review suggestions, Back up now, Test recovery, Organize sessions, Quarantine eligible files, Undo and View job history. Separate latest attempt, latest success and latest verified restore. Block destructive steps on stale proof, failed backups, missing keys or partial coverage of affected paths. Offer pause, retry and an emergency stop.

Exit test: unplug a destination mid-copy, revoke access, fill a test volume, simulate a wrong key, a missed daily job and a replacement computer. Verify alerts, retries, no overwrite, successful independent restore and an audit trail. Use synthetic data for destructive tests.

## Public release gate

First validate the complete workflow on an independent setup without the maintainer. Record task completion, wrong-client launches, false matches, protected-file violations, restore failures, scan time, CPU, memory and actual space reclaimed. Require no wrong-account launches, no protected-file changes and full recovery of the controlled dataset. Document limitations and publish a tested compatibility matrix. Do not claim support for untested operating systems or hosted providers.

Then review privacy, dependency licenses, open-source license choice, threat model, redacted diagnostics, accessibility, localization, signed updates and rollback, uninstall behavior, migration tests, security reporting and contributor guidance. Keep sample data fictional. Obtain explicit approval before publishing anything.
