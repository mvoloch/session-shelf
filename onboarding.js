// Local setup is separate from session access and maintenance permissions.
let setup, pref;
const stages = [
  "Computers",
  "Drives",
  "Profiles",
  "Folders",
  "Routine",
  "Review",
];
const defaults = () => ({
  projectRoot: "",
  backupDestinations: [],
  coordinator: "local",
  interval: "manual",
  hour: 9,
  retentionDays: 7,
  automation: [],
  indexText: false,
});
const automationNames = {
  assess: "Storage reports",
  backup: "Backups",
  archive: "Archive inactive conversations",
  quarantine: "Quarantine caches",
};
function setupState(state) {
  setup = state;
  devices = state.inventory;
  pref = structuredClone(state.preferences || defaults());
  selection = {};
  for (const r of devices.reports) {
    const id = r.device.id,
      prev = devices.plan.devices[id];
    if (!prev) continue;
    selection[id] = { captured: r.captured };
    for (const k of ["volumes", "sources"])
      selection[id][k] = r[k]
        .filter((x) => x.status !== "unavailable" && prev[k].includes(x.id))
        .map((x) => x.id);
  }
}
async function showDiscovery(action) {
  if (action === "discover") await api("discover");
  setupState(await api("setup-load"));
  reset("discovery");
  stage = 0;
  draw();
}
function setting(label, key, choices) {
  return (
    '<label class="row"><span class="body">' +
    esc(label) +
    '</span><select data-pref="' +
    key +
    '">' +
    choices
      .map(
        ([v, t]) =>
          '<option value="' +
          esc(v) +
          '" ' +
          (pref[key] === v ? "selected" : "") +
          ">" +
          esc(t) +
          "</option>",
      )
      .join("") +
    "</select></label>"
  );
}
document.addEventListener("change", (e) => {
  const x = e.target,
    k = x.dataset.pref,
    a = x.dataset.auto;
  if (page !== "discovery") return;
  if (k)
    pref[k] = ["hour", "retentionDays"].includes(k)
      ? Number(x.value)
      : k === "indexText"
        ? x.value === "true"
        : x.value;
  else if (a)
    pref.automation = x.checked
      ? [...pref.automation, a]
      : pref.automation.filter((n) => n !== a);
  else return;
  if (k === "interval" || a === "assess") {
    if (k === "interval")
      pref.automation = [
        ...pref.automation.filter((n) => n !== "assess"),
        ...(pref.interval === "daily" ? ["assess"] : []),
      ];
    else pref.interval = x.checked ? "daily" : "manual";
  }
  draw();
});
const hours = Array.from({ length: 24 }, (_, h) => [
  h,
  String(h).padStart(2, "0") + ":00",
]);
function setupView() {
  const { local, reports, plan, errors } = devices,
    chosen = reports.filter((r) => selection[r.device.id]);
  const saved =
    setup.preferences &&
    JSON.stringify(pref) === JSON.stringify(setup.preferences) &&
    chosen.length === Object.keys(plan.devices).length &&
    chosen.every((r) => {
      const id = r.device.id,
        old = plan.devices[id],
        now = selection[id];
      return (
        old &&
        old.captured === now.captured &&
        ["sources", "volumes"].every(
          (k) =>
            old[k].length === now[k].length &&
            old[k].every((v) => now[k].includes(v)),
        )
      );
    });
  const next = !chosen.length
    ? ""
    : stage < 5
      ? btn(
          "stage",
          "Next · " + stages[stage + 1] + " " + icon("arrow", 14),
          stage + 1,
          "primary",
        )
      : saved
        ? btn("nav", "View assessment", "assessment", "primary")
        : btn("setup-save", "Save plan", "", "primary");
  const controls =
    '<div class="between discoveryActions"><div class="flex">' +
    (stage
      ? btn("stage", "Back", stage - 1)
      : btn("nav", "Explore samples", "home")) +
    "</div>" +
    next +
    "</div>";
  const intro = [
    "Choose where the dashboard lives",
    "Which drives matter?",
    "Which tools and accounts do you use?",
    "Where should your work live?",
    "What should happen regularly?",
    "Review your plan",
  ];
  let body =
    heading(
      "Setup",
      "Step " + (stage + 1) + " of 6 · " + intro[stage],
      (setup.preferences || Object.keys(plan.devices).length
        ? btn("setup-reset", "Reset plan")
        : "") + btn("nav", "Overview", "home"),
    ) +
    '<div class="setupSteps">' +
    stages
      .map((n, i) =>
        !chosen.length && i
          ? "<span>" + n + "</span>"
          : btn(
              "stage",
              n,
              i,
              i === stage ? "primary" : i < stage ? "passed" : "",
            ),
      )
      .join("") +
    "</div>" +
    errors.map(note).join("");
  if (stage === 0) {
    body +=
      panel(
        "Your computers",
        reports
          .map((r) =>
            scopeItem(
              r,
              "device",
              {
                id: r.device.id,
                status:
                  r.device.id === local
                    ? "This computer"
                    : setup.paired.includes(r.device.id)
                      ? "Paired"
                      : "Snapshot only",
              },
              esc(r.device.name) + " · " + esc(r.device.system),
              date(r.captured) +
                " · " +
                r.volumes.length +
                " drives · " +
                r.sources.length +
                " source paths",
            ),
          )
          .join("") ||
          line(
            "Start with this computer",
            "List drives and known AI folders. No messages are read. The inventory stays here.",
          ),
        btn(
          "setup-scan",
          reports.some((r) => r.device.id === local)
            ? "Refresh this computer"
            : "Scan this computer",
          "",
          "primary",
        ),
      ) +
      panel(
        "Dashboard",
        setting("Where will you manage these computers?", "coordinator", [
          ["local", "On this computer"],
          ["review", "Plan another host later"],
        ]) +
          line(
            "Another computer",
            "Connect a Linux device using a previously trusted SSH connection. Only metadata comes back.",
            btn("setup-add", "Connect Linux"),
          ),
      ) +
      '<p class="explain">Reports contain local names and paths. Refreshing replaces inventory and reloads saved choices. Saving does not move the dashboard.</p>';
    for (const r of reports)
      if (r.issues.length)
        body +=
          "<details><summary>" +
          esc(r.device.name) +
          " · Coverage warnings</summary>" +
          r.issues.map(note).join("") +
          "</details>";
  }
  if (stage === 1 || stage === 2) {
    const bucket = stage === 1 ? "volumes" : "sources";
    body += note(
      stage === 1
        ? "Selecting a drive records it in your plan. Only a separate drive assessment walks eligible local fixed drives. Network, removable and cloud volumes may be inventory only."
        : "Select any combination. A detected path does not confirm an account. Opening messages always requires a separate action.",
    );
    for (const r of chosen) {
      const list = r[bucket],
        sel = selection[r.device.id][bucket];
      body += panel(
        esc(r.device.name),
        list
          .map((x) =>
            stage === 1
              ? scopeItem(
                  r,
                  bucket,
                  x,
                  esc(x.mount),
                  esc(x.kind) +
                    (x.status === "measured"
                      ? " · " + size(x.free) + " free of " + size(x.total)
                      : " · capacity unknown") +
                    (x.aliases.length ? " · " + esc(x.aliases.join(", ")) : ""),
                )
              : scopeItem(
                  r,
                  bucket,
                  x,
                  esc(x.tool) + " · " + esc(x.profile),
                  esc(x.path) +
                    " · " +
                    (x.capability === "transcripts"
                      ? "Transcript folder"
                      : x.tool === "T3" && x.profile === "Default"
                        ? "Local threads"
                        : x.tool === "Claude Desktop"
                          ? "Local Code cards"
                          : "Inventory only"),
                ),
          )
          .join("") ||
          note(
            "No paths detected. You can still inspect a folder in Assessment.",
          ),
        "<small>" + sel.length + " selected</small>",
      );
    }
    if (stage === 2)
      body += panel(
        "Message access",
        setting("What do you plan to use?", "indexText", [
          [false, "Metadata only"],
          [true, "Review local transcripts later"],
        ]) +
          line(
            "Private by default",
            "No AI service or API key is required. This setting never imports messages automatically.",
          ),
      );
  }
  if (stage === 3) {
    body +=
      panel(
        "Project library",
        line(
          "Existing local folder",
          pref.projectRoot ||
            "Optional. Work, Personal, Infrastructure, Lab and Archive are the supported categories.",
          (pref.projectRoot ? btn("setup-clear", "Clear", "root") : "") +
            btn("setup-folder", "Choose folder", "root"),
        ),
      ) +
      panel(
        "Backup destinations",
        pref.backupDestinations
          .map((p, i) =>
            line("Destination " + (i + 1), p, btn("setup-clear", "Remove", i)),
          )
          .join("") +
          line(
            "Keep independent copies",
            "Choose separate local folders for planning. Use a different device and an off-site copy. Store your recovery key elsewhere.",
            pref.backupDestinations.length < 2
              ? btn("setup-folder", "Add destination", "backup")
              : "",
          ),
      ) +
      note(
        "Use existing, non-overlapping folders outside synced or linked paths. No folders are created, moved or backed up. Use Backups to verify capacity and recovery.",
      );
  }
  if (stage === 4) {
    body +=
      panel(
        "Storage assessments",
        setting("Frequency", "interval", [
          ["manual", "On demand"],
          ["daily", "Daily"],
        ]) +
          (pref.interval === "daily"
            ? setting("Start hour on this computer", "hour", hours)
            : "") +
          line(
            "Activation is separate",
            "After saving, use Daily assessment to enable local reports while signed in.",
          ),
      ) +
      panel(
        "Other maintenance preferences",
        Object.entries(automationNames)
          .filter(([a]) => a !== "assess")
          .map(
            ([a, n]) =>
              '<label class="row choose"><input type="checkbox" data-auto="' +
              a +
              '" ' +
              (pref.automation.includes(a) ? "checked" : "") +
              '><span class="body">' +
              n +
              "<small>Planning only · no automated changes</small></span></label>",
          )
          .join("") +
          setting(
            "Minimum inactivity before archive review",
            "retentionDays",
            [7, 14, 30, 60, 90].map((n) => [n, n + " days"]),
          ),
      ) +
      note(
        "The minimum is seven full days. This threshold also applies to optional original sidebar reviews. Existing sidebar rules, cleanup and backup jobs stay unchanged.",
      );
  }
  if (stage === 5) {
    body += note(
      saved
        ? "Saved on this computer. Review the actions below when ready."
        : "Saving replaces the assessment scope, including for existing scheduled reports. It does not enable jobs, import messages or authorize cleanup.",
    );
    if (!db.private) body += originalQuestion(saved);
    for (const r of chosen) {
      const sel = selection[r.device.id];
      body += panel(
        esc(r.device.name),
        ["volumes", "sources"]
          .flatMap((k) =>
            r[k]
              .filter((x) => sel[k].includes(x.id))
              .map((x) =>
                line(
                  x.mount || x.tool + " · " + x.profile,
                  x.path || x.kind,
                  saved &&
                    pref.indexText &&
                    r.device.id === local &&
                    !db.private &&
                    (x.capability === "transcripts" ||
                      x.tool === "Claude Desktop" ||
                      (x.tool === "T3" && x.profile === "Default"))
                    ? btn("nav", "Connectors", "connectors")
                    : "",
                ),
              ),
          )
          .join("") ||
          note(
            "Nothing selected on this computer. Choose profiles for source assessment.",
          ),
      );
    }
    body += panel(
      "Preferences",
      line(
        "Dashboard on this computer",
        pref.coordinator === "review"
          ? "Review relocation later"
          : "Local only",
      ) +
        line(
          "Access",
          pref.indexText
            ? "Ask before importing local messages"
            : "Metadata only",
        ) +
        line(
          "Projects",
          pref.projectRoot || "No folder selected",
          saved && pref.projectRoot && !db.private
            ? btn("setup-projects", "Use this folder")
            : "",
        ) +
        line(
          "Backup plan",
          pref.backupDestinations.join(" • ") || "No destinations selected",
          saved ? btn("nav", "Backups", "vault") : "",
        ) +
        line(
          "Planned reports",
          pref.interval === "daily"
            ? "Daily from " +
                hours[pref.hour][1] +
                " · separate activation required"
            : "On demand",
          saved && pref.interval === "daily"
            ? btn("setup-task", "Daily assessment")
            : "",
        ) +
        line(
          "Maintenance preferences",
          pref.retentionDays +
            " days inactive · " +
            (pref.automation
              .filter((x) => x !== "assess")
              .map((x) => automationNames[x])
              .join(", ") || "No extra automation") +
            " · planning only",
        ),
    );
  }
  return body + controls;
}
async function setupAction(a, v, approved) {
  if (a === "setup-scan") {
    if (!approved && devices.reports.length)
      return confirmAction(
        "Refresh inventory?",
        "Unsaved choices will reset. Select the refreshed scope and save again.",
        a,
        v,
      );
    modal.close();
    await showDiscovery("discover");
    if (!Object.keys(selection).length) {
      selection[devices.local] = {
        captured: devices.reports.find((r) => r.device.id === devices.local)
          .captured,
        volumes: [],
        sources: [],
      };
      draw();
    }
    return;
  }
  if (a === "setup-folder") {
    const path = await api(a);
    if (path) {
      if (v === "root") pref.projectRoot = path;
      else pref.backupDestinations.push(path);
    }
  } else if (a === "setup-clear") {
    if (v === "root") pref.projectRoot = "";
    else pref.backupDestinations.splice(+v, 1);
  } else if (a === "setup-reset") {
    if (!approved)
      return confirmAction(
        "Reset this plan?",
        "This clears saved choices and preferences. Reports, connections, files and schedules remain. Disable active reports separately in Activity.",
        a,
        v,
      );
    setupState(await api(a));
    set(await api("load"));
    stage = 0;
  } else if (a === "setup-save") {
    try {
      setupState(await api(a, { choices: selection, preferences: pref }));
    } catch (e) {
      return popup(
        "<h2>Plan could not be saved</h2>" +
          note(
            "Check for missing or overlapping folders. If an inventory changed, reload Setup and choose again.",
          ),
      );
    }
    set(await api("load"));
    toast("Plan saved on this computer.");
    $("scroll").scrollTop = 0;
  } else if (a === "setup-projects") {
    if (!approved)
      return confirmAction(
        "Use this folder?",
        "Create any missing Work, Personal, Infrastructure, Lab and Archive categories here. Existing projects stay where they are.",
        a,
        v,
      );
    set(await api(a));
    reset("projects");
  } else if (a === "setup-add") {
    const aliases = await api("setup-aliases");
    return popup(
      "<h2>Connect a Linux computer</h2>" +
        note(
          "Use an existing trusted OpenSSH alias. Connecting refreshes inventory, stores the alias and reloads saved choices. No passwords are collected.",
        ) +
        (aliases.length
          ? aliases
              .map((x) =>
                line(
                  x,
                  "Trusted configuration required",
                  btn("setup-pair", "Connect", x),
                ),
              )
              .join("")
          : note(
              "No aliases detected in your SSH config. Skip this step to use this computer alone.",
            )),
    );
  } else if (a === "setup-pair") {
    if (!approved)
      return confirmAction(
        "Connect to " + esc(v) + "?",
        "Use only a known computer with a verified host key. Saved metadata includes device and folder names.",
        a,
        v,
      );
    await api(a, { alias: v });
    modal.close();
    return showDiscovery("devices");
  } else if (a === "setup-task") {
    const t = await api("setup-status"),
      hour = page === "discovery" ? pref.hour : t.settings.hour;
    return popup(
      "<h2>Daily assessment</h2>" +
        line(
          "Windows task · " + t.state,
          t.settings.paused
            ? "Paused in Activity"
            : t.settings.enabled
              ? "Daily reports enabled"
              : "Reports off",
        ) +
        note(
          "Enable installs a task for your user that checks hourly and at sign-in. It only measures selected sources and runs while signed in. Disable removes this installation’s task and turns off daily reports.",
        ) +
        '<label>Start hour <select id="reportHour">' +
        hours
          .map(
            ([i, s]) =>
              '<option value="' +
              i +
              '" ' +
              (hour === i ? "selected" : "") +
              ">" +
              s +
              "</option>",
          )
          .join("") +
        '</select></label><div class="filters">' +
        btn("setup-enable", "Enable daily", "", "primary") +
        btn("setup-disable", "Disable") +
        "</div>",
    );
  } else if (a === "setup-enable" || a === "setup-disable") {
    try {
      await api(a, { hour: Number($("reportHour").value) });
    } catch (e) {
      return popup(
        "<h2>Check the report setup</h2>" +
          note(
            "Choose a detected source on every selected computer, pair remote computers and save the plan. Check Windows task permissions and retry.",
          ),
      );
    }
    modal.close();
    return handleOps("ops-page", "activity");
  }
  modal.close();
  draw();
}
