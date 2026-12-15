let ops, cleanToken;
const line = (title, info, buttons = "") =>
  `<div class="row"><div class="body wrap"><b>${esc(title)}</b><small>${esc(info)}</small></div>${buttons}</div>`;
const note = (text) => '<p class="notice wrap">' + esc(text) + "</p>";
function assessmentView() {
  return (
    heading(
      "Assessment",
      "Inspect one folder or scan the locations in your saved plan. Scans leave your files in place.",
      btn("nav", "Setup", "discovery") +
        btn(
          "ops-run",
          "Assess sources",
          "",
          ops.selected.length ? "primary" : "secondary",
        ),
    ) +
    '<div class="filters">' +
    btn("ops-local", "Scan selected local drives") +
    btn(
      "ops-folder",
      "Inspect folder",
      "",
      ops.selected.length ? "secondary" : "primary",
    ) +
    btn("ops-compare", "Compare file contents") +
    btn("ops-repos", "Check Git copies") +
    "</div>" +
    (!ops.selected.length
      ? note(
          "Choose computers, drives and sources in Setup, then save the plan. You can also inspect one local folder now.",
        )
      : "") +
    (ops.settings.paused
      ? note("Assessment jobs are paused. Resume in Activity.")
      : "") +
    panel(
      "Latest readings",
      ops.reports
        .map((r, i) =>
          line(
            r.folder || r.device.name,
            date(r.captured) +
              " · " +
              r.mode +
              " · " +
              num(r.files) +
              " files · " +
              size(r.allocated) +
              " on disk · " +
              (r.complete ? "Complete within scope" : "Partial coverage"),
            btn("ops-detail", "Review", i),
          ),
        )
        .join("") || note("No readings yet."),
    ) +
    panel(
      "Before reclaiming space",
      line(
        "Keep history and working copies",
        "Back up original work to separate storage and test recovery. Matching contents alone cannot prove a copy is disposable.",
        btn("nav", "Backups", "vault"),
      ) +
        line(
          "Regenerable files",
          "Review rules and preview eligible files before quarantine.",
          btn("nav", "Cleanup", "care"),
        ),
    )
  );
}
function reportDetail(r) {
  const counts = r.decision_counts;
  popup(
    "<h2>" +
      esc(r.folder || r.device.name) +
      "</h2>" +
      note(
        date(r.captured) +
          " · " +
          num(r.files) +
          " files · " +
          size(r.logical) +
          " logical · " +
          size(r.allocated) +
          " allocated",
      ) +
      line(
        r.complete ? "Complete within scope" : "Partial coverage",
        r.skipped +
          " skipped · " +
          r.errors +
          " errors · " +
          r.unknown +
          " unknown allocations · " +
          (r.excluded || []).length +
          " excluded roots" +
          (r.limit_reached ? " · file limit reached" : ""),
      ) +
      (r.excluded || [])
        .map((p) => line(p, "Excluded from traversal"))
        .join("") +
      r.groups
        .map((g) =>
          line(
            g.path,
            num(g.files) + " files · " + size(g.allocated) + " on disk",
          ),
        )
        .join("") +
      "<h3>Review before acting</h3>" +
      note(
        counts.Review +
          " review flags · " +
          counts.Protected +
          " protected flags. Sample below. All other files remain unclassified and untouched.",
      ) +
      r.findings
        .slice()
        .sort(
          (a, b) =>
            Number(b.decision === "Review") - Number(a.decision === "Review"),
        )
        .slice(0, 100)
        .map((f) =>
          line(f.decision + " · " + f.reason, f.path + " · " + size(f.bytes)),
        )
        .join("") +
      (r.mode === "duplicate comparison"
        ? "<h3>Equal content</h3>" +
          note(
            r.hash_files +
              " files compared · " +
              r.hash_errors +
              " read errors · " +
              r.duplicates.length +
              " matching groups shown" +
              (r.hash_limited ? " · comparison limited" : ""),
          ) +
          r.duplicates
            .map((d) => line(size(d.bytes), d.paths.join("  •  ")))
            .join("")
        : ""),
  );
}
function activityView() {
  const s = ops.settings;
  return (
    heading(
      "Scheduled checks",
      "See when checks ran and what needs attention. Pausing stops new scans and folder backups.",
      btn("ops-settings", s.paused ? "Resume jobs" : "Pause jobs", "pause") +
        btn("ops-schedule", "Daily assessment"),
    ) +
    (ops.events
      .find((e) => e.status !== "skipped" && e.status !== "running")
      ?.status.match(/^(failed|partial|interrupted)$/)
      ? note(
          "The latest attempt needs attention. Review job details before relying on it.",
        )
      : "") +
    panel(
      "Scan schedule",
      line(
        s.paused
          ? "Paused"
          : s.enabled
            ? "Daily assessments enabled"
            : "Manual scans",
        s.enabled
          ? "Runs daily from " +
              s.hour +
              ":00 local time. Requires a scheduling app to be installed."
          : "Scheduling is optional. Backup and cleanup are separate.",
        btn("ops-run", "Run now"),
      ) +
        line(
          "Trusted computers",
          ops.peers.length +
            " remote connections · " +
            ops.selected.length +
            " computers in the saved plan",
          btn("helpPeer", "Connect device"),
        ) +
        ops.peers
          .map((id) =>
            line(
              ops.reports.find((r) => r.device.id === id)?.device.name || id,
              "Reports stay on this computer after disconnecting",
              btn("ops-forget", "Disconnect", id),
            ),
          )
          .join(""),
    ) +
    panel(
      "Recent jobs",
      ops.events
        .map((e, i) =>
          line(
            e.kind + " · " + e.status,
            date(e.started) +
              (e.ended ? " · " + Math.round(e.ended - e.started) + " s" : ""),
            btn("ops-event", "Details", i),
          ),
        )
        .join("") || note("Run an assessment to start the job history."),
    )
  );
}
function batchReview(mode) {
  const b = db.batch,
    assign = mode === "assign",
    items = assign ? b.suggestions : b.archive.map((uid) => ({ uid }));
  popup(
    '<h2>Organize conversations</h2><div class="filters">' +
      btn(
        "ops-review",
        "Project suggestions · " + b.suggestions.length,
        "assign",
        assign ? "primary" : "secondary",
      ) +
      btn(
        "ops-review",
        "Inactive · " + b.archive.length,
        "shelve",
        assign ? "secondary" : "primary",
      ) +
      (b.undo ? btn("ops-undo", "Undo last batch") : "") +
      "</div>" +
      note(
        "Changes only affect Shelf. " +
          (assign
            ? "Check the project beside each title before assigning it. Files stay in place."
            : "Only chats inactive for more than seven full days qualify. Find them again in Archived."),
      ) +
      (items.length
        ? '<label class="batchFind">Find a conversation or project<input type="search" id="matchFilter" placeholder="Filter this list"></label><div class="batchList">' +
          items
            .map((x) => {
              let r = db.rows[x.uid];
              return `<label class="row"><input type="checkbox" data-choice="${x.uid}"><span class="body wrap">${esc(r.title)}<small>${esc(source(r.source))} · ${esc(assign ? x.project + " · " + x.reason + " (" + x.confidence + ")" : date(r.last_activity))}</small></span></label>`;
            })
            .join("") +
          '</div><p id="batchCount" role="status">No conversations selected. Choose up to 200.</p>' +
          btn(
            "ops-batch",
            assign ? "Assign selected in Shelf" : "Archive selected in Shelf",
            mode,
            "primary",
          )
        : empty(
            assign ? "No project suggestions" : "No inactive chats to shelve",
            assign
              ? "Open a conversation and select More actions, then Change project."
              : "Recent conversations stay visible.",
          )) +
      btn("ops-unassigned", "Review unassigned individually"),
  );
}
document.addEventListener("input", (e) => {
  if (e.target.id !== "matchFilter" && !e.target.matches("[data-choice]"))
    return;
  const query = fold($("matchFilter").value.trim());
  let selected = 0,
    visible = 0;
  for (const input of modal.querySelectorAll("[data-choice]")) {
    const row = input.closest("label");
    row.hidden = !input.checked && !fold(row.textContent).includes(query);
    if (!row.hidden) visible++;
    if (input.checked) selected++;
  }
  $("batchCount").textContent =
    visible +
    " shown · " +
    selected +
    " selected (up to 200). Selected chats stay visible.";
});
function backupDialog(action, snapshot) {
  const save = action === "ops-save",
    browse = action === "ops-list";
  const title = save
    ? "Back up a folder"
    : browse
      ? "Find a backup"
      : "Restore a copy";
  const purpose = save
    ? "Save an encrypted copy on a separate drive. Close the project and review sensitive files first."
    : browse
      ? "See available backups by date. This step won’t restore any files."
      : "Your files will go into a new folder. The originals stay in place.";
  const field = (id, label) =>
    `<label for="${id}">${label}</label><input class="field" type="password" id="${id}" aria-describedby="backupHint" autocomplete="off">`;
  popup(
    `<h2>${title}</h2><p>${purpose}</p>` +
      (db.destinations?.length
        ? '<label for="repository">Backup location</label> <select id="repository"><option value="">Choose a folder in the next step</option>' +
          db.destinations
            .map((p) => `<option value="${esc(p)}">${esc(p)}</option>`)
            .join("") +
          "</select>"
        : "") +
      '<p id="backupHint">' +
      (save
        ? "For a new backup, choose a password and keep it somewhere safe off this computer. For an existing backup, use its original password."
        : "Enter the password you used when creating the backup.") +
      "</p>" +
      field("secret", "Backup password") +
      (save ? field("again", "Confirm password") : "") +
      '<div id="backupError" role="alert"></div>' +
      "<b>What happens next</b><ol><li>Choose your trusted copy of restic.exe, the tool that encrypts and checks backups.</li>" +
      '<li id="pickBackup">' +
      (save
        ? "Select an empty folder for a new backup or an existing backup folder."
        : "Select the folder containing your backup.") +
      "</li>" +
      (browse
        ? ""
        : "<li>" +
          (save
            ? "Choose the project folder to start the backup."
            : "Choose where to create the restored folder. Recovery starts immediately.") +
          "</li>") +
      '</ol><div class="flex">' +
      btn("yes-" + action, "Choose Restic…", snapshot, "primary") +
      btn("close", "Cancel") +
      "</div>",
  );
  if ($("repository"))
    $("repository").onchange = () => {
      $("pickBackup").hidden = !!$("repository").value;
    };
  $("secret").focus();
}

function backupResult(result, save) {
  const heading = save ? "Backup verified" : "Copy restored and verified";
  const partial = save
    ? "Some items were left out"
    : "Restored from a partial backup";
  const skipped = result.skipped;
  popup(
    "<h2>" +
      (result.complete ? heading : partial) +
      "</h2>" +
      line(
        save ? result.repository : result.path,
        result.files + " files · " + size(result.bytes),
      ) +
      (skipped.length
        ? note(
            skipped.length +
              " exclusions in this backup. Keep the original folder.",
          ) +
          "<details><summary>Review excluded items" +
          (skipped.length > 50 ? " (first 50)" : "") +
          "</summary>" +
          skipped
            .slice(0, 50)
            .map((x) => line(x.path, x.reason))
            .join("") +
          "</details>"
        : "") +
      "<p>" +
      (save
        ? "Keep the originals. Try restoring a copy and open the files you need."
        : "Open the restored files to check that you have what you need.") +
      "</p>" +
      "<details><summary>Backup details</summary>" +
      line("Original folder", result.source) +
      line("Backup ID", result.snapshot) +
      "</details>" +
      '<div class="flex">' +
      (save ? btn("ops-list", "Find a backup to restore") : "") +
      btn("close", "Done", "", "primary") +
      "</div>",
  );
}

async function handleOps(a, v, approved) {
  if (a === "ops-page") {
    ops = await api("ops-dashboard");
    modal.close();
    reset(v);
    draw();
    return;
  }
  if (a === "ops-capacity") {
    if (!approved)
      return confirmAction(
        "Check backup space",
        "Choose the folder to back up, then a possible backup location. This only checks file details and available space; it does not copy files.",
        a,
        v,
      );
    modal.close();
    const c = await api(a);
    if (c)
      popup(
        "<h2>Backup planning</h2>" +
          line(c.source, size(c.logical) + " measured") +
          line(
            c.destination,
            size(c.free) +
              " free. Temporary workspace has " +
              size(c.temporary) +
              " free.",
          ) +
          c.warnings.map(note).join("") +
          note(
            "Leave extra space. Two folders may share one drive. Keep a backup elsewhere and store the password separately.",
          ) +
          btn("ops-save", "Protect folder"),
      );
    return;
  }
  if (a === "ops-detail") return reportDetail(ops.reports[+v]);
  if (a === "ops-event")
    return popup(
      "<h2>Job details</h2><pre>" +
        esc(JSON.stringify(ops.events[+v].detail, null, 2)) +
        "</pre>",
    );
  if (a === "ops-review") return batchReview(v || "assign");
  if (a === "ops-unassigned") {
    modal.close();
    return act("organize", "");
  }
  if (a === "ops-batch" || a === "ops-undo") {
    const ids = Array.from(
      modal.querySelectorAll("[data-choice]:checked"),
      (e) => +e.dataset.choice,
    );
    if (a === "ops-batch" && (!ids.length || ids.length > 200))
      return toast("Choose between 1 and 200 conversations.");
    set(await api(a, { ids, mode: v, token: db.batch.undo }));
    modal.close();
    reset("projects");
    draw();
    popup(
      "<h2>" +
        (a === "ops-undo"
          ? "Last batch undone"
          : num(ids.length) +
            (v === "assign" ? " assigned to projects" : " archived in Shelf")) +
        "</h2><p>Your original chats and files are unchanged.</p>" +
        btn("close", "Done", "", "primary") +
        (a === "ops-batch" && db.batch.undo
          ? btn("ops-undo", "Undo this batch")
          : ""),
    );
    return;
  }
  if (a === "ops-schedule") return setupAction("setup-task", "", false);
  if (a === "ops-settings") {
    const s = ops.settings;
    await api(a, {
      paused: v === "pause" ? !s.paused : s.paused,
      enabled: v === "pause" ? s.enabled : v === "enable",
      hour: v === "enable" ? $("hour").valueAsNumber : s.hour,
    });
    return handleOps("ops-page", "activity");
  }
  if (a === "ops-forget") {
    await api(a, { device: v });
    return handleOps("ops-page", "activity");
  }
  if (["ops-save", "ops-list", "ops-restore"].includes(a)) {
    const save = a === "ops-save";
    if (!approved) return backupDialog(a, v);
    const destination = $("repository")?.value;
    const password = $("secret").value;
    if (!password || (save && password !== $("again").value)) {
      const field = $(password ? "again" : "secret");
      $("backupError").innerHTML = note(
        password
          ? "The passwords don’t match. Enter the same password in both fields."
          : "Enter your backup password to continue.",
      );
      field.focus();
      field.select();
      return;
    }
    modal.close();
    modal.innerHTML = "";
    const result = await api(a, { password, destination, snapshot: v });
    if (!result) return backupDialog(a, v);
    if (a === "ops-list")
      return popup(
        "<h2>Choose a backup</h2>" +
          (result.length
            ? "<p>Newest first. You’ll choose a new location before any files are restored.</p>" +
              result
                .map((x) =>
                  line(
                    date(x.time),
                    "Backup ID · " + x.snapshot,
                    btn("ops-restore", "Review restore", x.snapshot),
                  ),
                )
                .join("")
            : "<p>No verified backups found here. Check your drive and choose the folder where you saved the backup.</p>" +
              btn("ops-list", "Try another location", "", "primary")),
      );
    return backupResult(result, save);
  }
  if (!approved && ["ops-compare", "ops-local"].includes(a))
    return confirmAction(
      "Confirm scope",
      a === "ops-compare"
        ? "Read contents of eligible local files in a chosen folder to compare hashes. No file will be removed."
        : "Read metadata on selected fixed local drives and sources. Large scans can take several minutes.",
      a,
      v,
    );
  modal.close();
  const result = await api(a === "ops-compare" ? "ops-folder" : a, {
    compare: a === "ops-compare",
  });
  if (result == null) return;
  if (a === "ops-repos")
    return popup(
      "<h2>Git working copies</h2>" +
        note(
          "Matching labels suggest shared origins. Local changes, ignored files and remote freshness are unverified. Keep each working copy.",
        ) +
        (result
          .map((r) =>
            line(
              r.path,
              "Group " +
                r.identity.slice(0, 10) +
                " · working copies " +
                (r.worktrees ?? "unknown") +
                " · commits ahead of local reference " +
                (r.ahead ?? "unknown"),
            ),
          )
          .join("") ||
          note("No accessible repositories detected at this level.")),
    );
  await handleOps("ops-page", "assessment");
  if (a === "ops-run") toast("Assessment · " + result);
  else reportDetail(result);
}
