let ops, cleanToken;
const line = (title, info, buttons = "") =>
  `<div class="row"><div class="body wrap"><b>${esc(title)}</b><small>${esc(info)}</small></div>${buttons}</div>`;
const note = (text) => '<p class="notice wrap">' + esc(text) + "</p>";
function assessmentView() {
  return (
    heading(
      "Assessment",
      "Read file metadata first. Occupied space is not a savings estimate.",
      btn("nav", "Discovery", "discovery") +
        btn("ops-run", "Assess sources", "", "primary"),
    ) +
    '<div class="filters">' +
    btn("ops-local", "Scan selected local drives") +
    btn("ops-folder", "Inspect folder") +
    btn("ops-compare", "Compare file contents") +
    btn("ops-repos", "Check Git copies") +
    "</div>" +
    (!ops.selected.length
      ? note(
          "Choose computers, drives and sources in Discovery, then save the plan. You can also inspect one local folder now.",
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
      "Activity",
      "Job history stays on this computer. Pause stops new assessment and folder protection jobs.",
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
      "Coordinator",
      line(
        s.paused
          ? "Paused"
          : s.enabled
            ? "Daily assessments enabled"
            : "Manual assessments",
        s.enabled
          ? "Due from " +
              s.hour +
              ":00 local time. Requires an installed scheduler."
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
              "Disconnecting keeps reports",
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
    '<h2>Organize sessions</h2><div class="filters">' +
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
            ? "Check the evidence before accepting a match."
            : "Only conversations with confirmed activity older than 168 hours qualify. Shelved conversations stay in Archived."),
      ) +
      (items.length
        ? "<p>Choose up to 200 conversations.</p>" +
          items
            .map((x) => {
              let r = db.rows[x.uid];
              return `<label class="row"><input type="checkbox" data-choice="${x.uid}"><span class="body wrap">${esc(r.title)}<small>${esc(source(r.source))} · ${esc(assign ? x.project + " · " + x.reason + " (" + x.confidence + ")" : date(r.last_activity))}</small></span></label>`;
            })
            .join("") +
          btn(
            "ops-batch",
            assign ? "Assign selected" : "Shelve selected",
            mode,
            "primary",
          )
        : note("No eligible matches.")) +
      btn("ops-unassigned", "Review unassigned individually"),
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
        "Choose the source folder, then a possible backup destination. This saves a metadata report only.",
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
            "Allow extra space for overhead. Separate paths cannot prove physical independence. Keep one recovery copy off-site and the key elsewhere.",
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
    reset("sessions");
    draw();
    toast("Shelf updated. Original conversations are unchanged.");
    return;
  }
  if (a === "ops-schedule")
    return popup(
      "<h2>Daily assessment</h2>" +
        note(
          "Report only. Run the scheduler installer once from the source folder on Windows. It checks hourly while you are signed in. Existing backup and cleanup tasks stay separate.",
        ) +
        '<pre>python -B scheduler.py install --apply</pre><label>Start hour (0–23)<input type="number" class="field" min="0" max="23" id="hour" value="' +
        Number(ops.settings.hour) +
        '"></label>' +
        btn("ops-settings", "Enable daily", "enable", "primary") +
        btn("ops-settings", "Disable", "disable"),
    );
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
    if (!approved)
      return popup(
        "<h2>" +
          (save
            ? "Protect a folder"
            : a === "ops-list"
              ? "Browse recovery copies"
              : "Recover to a new folder") +
          "</h2>" +
          note(
            "Choose a trusted Restic program, then the encrypted repository folder. " +
              (save
                ? "Finally select a closed project folder. Use a separate drive with enough space. Keep the password elsewhere. Review sensitive files first. Exclusions can leave a partial backup."
                : a === "ops-list"
                  ? "Only verified folder snapshots appear."
                  : "Finally select the destination parent folder."),
          ) +
          '<input class="field" type="password" id="secret" placeholder="Repository password" autocomplete="off">' +
          (save
            ? '<input class="field" type="password" id="again" placeholder="Repeat password">'
            : "") +
          btn("yes-" + a, "Choose Restic and repository", v, "primary"),
      );
    const password = $("secret").value;
    if (!password || (save && password !== $("again").value))
      return toast("Check the repository password.");
    modal.close();
    modal.innerHTML = "";
    const result = await api(a, { password, snapshot: v });
    if (!result) return;
    if (a === "ops-list")
      return popup(
        "<h2>Folder snapshots</h2>" +
          (result
            .map((x) =>
              line(
                date(x.time),
                x.snapshot,
                btn("ops-restore", "Restore", x.snapshot),
              ),
            )
            .join("") || note("No verified snapshots found.")),
      );
    return popup(
      "<h2>" +
        (result.complete ? "Verified" : "Partial · review exclusions") +
        "</h2>" +
        line(
          result.path || result.source,
          result.files +
            " files · " +
            size(result.bytes) +
            " · " +
            result.snapshot,
        ) +
        note(
          result.skipped.length +
            " exclusions. Keep originals until independent recovery is proven.",
        ) +
        "<pre>" +
        esc(JSON.stringify(result.skipped.slice(0, 50), null, 2)) +
        "</pre>",
    );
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
