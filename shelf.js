"use strict";
const $ = (id) => document.getElementById(id),
  q = $("query"),
  modal = $("dialog");
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const fold = (x) => x.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
const names = {
  home: "Home",
  settings: "Settings",
  discovery: "Setup",
  sessions: "Conversations",
  timeline: "Timeline",
  projects: "Organize",
  connectors: "Connected apps",
  assessment: "Assessment",
  activity: "Scheduled checks",
  storage: "Storage",
  care: "Clean up",
  review: "File review",
  vault: "Backups",
};
const paths = {
  settings:
    "M3 6h4m4 0h10M3 18h10m4 0h4M3 12h12m4 0h2M7 4h4v4H7zM13 16h4v4h-4zM15 10h4v4h-4z",
  connectors: "M8 12h8M10 7H7a5 5 0 0 0 0 10h3M14 7h3a5 5 0 0 1 0 10h-3",
  assessment: "M2 4h20v16H2zM6 16V9m6 7V6m6 10v-4",
  activity: "M1 12h6l3-8 4 16 3-8h6",
  discovery: "M2 3h20v13H2zM8 21h8M12 16v5M6 12l4-4 3 3 4-4",
  home: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  sessions:
    "M21 14a4 4 0 0 1-4 4H9l-6 4V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4zM8 9h8M8 13h5",
  timeline:
    "M6 8v8M6 2a3 3 0 1 1 0 6 3 3 0 1 1 0-6M6 16a3 3 0 1 1 0 6 3 3 0 1 1 0-6M13 5h8M13 19h6",
  projects:
    "M2 6a2 2 0 0 1 2-2h6l3 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2zM2 10h20",
  storage: "M2 14l4-10h12l4 10v6H2zM2 14h20M6 17h1M10 17h1",
  care: "M10 4q0 7 7 7-7 0-7 9 0-9-8-9 8 0 8-7M19 2v6M16 5h6M19 16v5M16.5 18.5h5",
  review:
    "M13 21H4V3h10l5 5v4M13 3v6h6M16 13a4 4 0 1 1 0 8 4 4 0 1 1 0-8M19 20l3 3",
  vault:
    "M7 18H6a5 5 0 0 1 0-10 7 7 0 0 1 13 2 4 4 0 0 1-1 8h-1M12 21V11m-4 4 4-4 4 4",
  search: "M10 3a7 7 0 1 0 0 14 7 7 0 1 0 0-14M15 15l6 6",
  star: "M12 2l3 6.4 7 1-5 5 1 7-6-3.4-6 3.4 1-7-5-5 7-1z",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  add: "M5 12h14M12 5v14",
  refresh:
    "M20 4v6h-6M4 20v-6h6M4 9a8.4 8.4 0 0 1 16 1M20 15a8.4 8.4 0 0 1-16-1",
  close: "M6 6l12 12M6 18 18 6",
  terminal: "M4 6l6 6-6 6M12 18h8",
};
function icon(k, n = 18, fill = false) {
  return `<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="${fill ? "currentColor" : "none"}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
}
const btn = (a, t, v = "", c = "secondary", hint = "") =>
  `<button data-action="${a}" data-v="${esc(v)}" class="${c}" ${hint ? 'title="' + esc(hint) + '" aria-label="' + esc(hint) + '"' : ""}>${t}</button>`;
const map = new Map(
  Object.entries({
    "A classificar": "Unassigned",
    "Sem projeto": "Unassigned",
    Arquivo: "Archive",
    "Arquivo externo": "External archive",
    "A confirmar": "Unverified",
    "Sem título": "Untitled",
    Corporativo: "Work",
    Pessoal: "Personal",
    Infraestrutura: "Infrastructure",
    Laboratorio: "Lab",
  }),
);
const label = (s) => esc(map.get(s) || s),
  source = (s) =>
    esc(
      s
        .replace("Empresa", "Work")
        .replace("A confirmar", "Unverified")
        .replace("Cérebro", "Journal")
        .replace("Arquivo", "Archive"),
    );
const num = (n) => n.toLocaleString("en-US"),
  size = (n) =>
    n == null
      ? "—"
      : Math.abs(n) >= 1e9
        ? (n / 1e9).toFixed(1) + " GB"
        : Math.abs(n) >= 1e6
          ? (n / 1e6).toFixed(1) + " MB"
          : Math.abs(n) >= 1e3
            ? Math.round(n / 1000) + " KB"
            : n + " B";
const date = (t) =>
  t
    ? new Date(typeof t === "number" ? t * 1000 : t).toLocaleString("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Unknown date";
function age(t) {
  let m = Math.floor((Date.now() / 1000 - t) / 60);
  return !t
    ? "—"
    : m < 0
      ? date(t)
      : m < 1
        ? "Just now"
        : m < 60
          ? m + "m ago"
          : m < 1440
            ? Math.floor(m / 60) + "h ago"
            : m < 10080
              ? Math.floor(m / 1440) + "d ago"
              : new Date(t * 1000).toLocaleDateString("en-US", {
                  month: "short",
                  day: "numeric",
                  year: "numeric",
                });
}
const tint = ["#6569df", "#0a9880", "#cf7149", "#925bc6", "#4886dc"];
const dot = (i) => `<i class="dot" style="--c:${tint[i % 5]}"></i>`;
function mark(s) {
  const m = /claude/i.test(s)
    ? [
        "#ce612f",
        "#ffede4",
        `<svg width="23" height="23" viewBox="0 0 24 24">${Array.from({ length: 12 }, (_, i) => `<path transform="rotate(${30 * i} 12 12)" d="M12 12V${i % 2 ? 4 : 2}" stroke="currentColor" stroke-linecap="round" stroke-width="2.2"/>`).join("")}</svg>`,
      ]
    : /^T3/.test(s)
      ? ["#7951c7", "#efeaff", "T3"]
      : /codex/i.test(s)
        ? ["#326bd0", "#e5efff", icon("terminal", 21)]
        : ["#168773", "#def6ef", "✦"];
  return `<span class="mark" style="--fg:${m[0]};--tint:${m[1]}">${m[2]}</span>`;
}
let db,
  page = "home",
  filter = "Active",
  project = "",
  origin = "",
  related = null,
  limit = 45,
  care,
  report,
  snaps = [],
  timer,
  busy = false,
  ordered,
  active,
  groups,
  reverse = false;
const empty = (a, b = "") => `<div class="empty"><b>${a}</b>${b}</div>`;
const heading = (a, b, c = "") =>
  `<div class="title"><div><h1>${a}</h1><p>${b}</p></div><div class="flex">${c}</div></div>`;
const panel = (a, b, c = "", compact = false) =>
  `<div class="panel ${compact ? "compact" : ""}"><div class="panelHead"><h2>${a}</h2>${c}</div>${b}</div>`;
function group(rows, key) {
  let m = new Map();
  for (const r of rows) {
    const k = r[key];
    m.set(k, (m.get(k) || 0) + 1);
  }
  return [...m].sort((a, b) => b[1] - a[1]);
}
function set(data) {
  db = data;
  for (let r of db.rows)
    r.search = fold(
      [
        r.project,
        r.id,
        r.title,
        r.date,
        r.source,
        r.last,
        map.get(r.project),
      ].join(" "),
    );
  ordered = db.rows.slice().sort((a, b) => b.time - a.time);
  const seen = new Set();
  active = ordered
    .filter(
      (r) =>
        !r.auto &&
        !r.archived &&
        !r.shelved &&
        !r.hidden &&
        !r.mirror &&
        !["archive", "turn"].includes(r.kind),
    )
    .filter((r) => {
      const key = JSON.stringify([r.source, r.id]);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  groups = group(active, "project").filter(([p]) => p !== "Unassigned");
  window.ready = true;
}
function row(r, reason = "") {
  let info = [
    r.project === "Unassigned" && r.suggestion
      ? "Suggested · " + esc(r.suggestion)
      : label(r.project),
    r.kind === "turn" ? "Activity note" : source(r.source),
    r.copyUids?.length
      ? r.copyUids.length + " linked"
      : Number.isInteger(r.primaryUid)
        ? "Linked copy"
        : "",
    r.quiet ? "Quiet · star to restore" : "",
    esc(reason),
  ]
    .filter(Boolean)
    .join(" &nbsp;·&nbsp; ");
  const editable = !["archive", "turn"].includes(r.kind);
  return `<div class="row">${filter === "Unassigned" && !related ? btn("assign", r.suggestion ? "Review" : "Assign", r.uid, "secondary") : mark(r.source)}${btn("detail", `<strong class="ellipsis" title="${esc(r.title)}">${label(r.title) || "Untitled"}</strong><small class="ellipsis">${info}</small>`, r.uid, "body")}
 ${r.running ? '<span class="tag live">Running</span>' : r.archived ? '<span class="tag">Archived</span>' : ""}<span class="meta" title="${date(r.time)}">${page === "timeline" && r.time ? new Date(r.time * 1000).toLocaleTimeString("en-US", { timeStyle: "short" }) : age(r.time)}</span>
 ${r.launch ? btn("launch", icon("arrow", 16), r.uid, "resume", "Open in " + r.destination) : ""}${editable ? btn("star", icon("star", 17, r.star), r.uid, "star" + (r.star ? " on" : ""), r.star ? "Remove favorite" : "Add favorite") : ""}</div>`;
}
function list(rows) {
  let prev = "",
    html = "";
  for (const r of rows.slice(0, limit)) {
    if (page === "timeline") {
      const day = r.time
        ? new Date(r.time * 1000).toLocaleDateString("en-US", {
            dateStyle: "full",
          })
        : "Unknown date";
      if (prev !== day) html += '<h3 class="day">' + day + "</h3>";
      prev = day;
    }
    html += row(r, related?.get(r.uid));
  }
  return (
    (html && page === "timeline"
      ? '<div class="thread">' + html + "</div>"
      : html) +
      (rows.length > limit
        ? btn(
            "more",
            "Show more · " + num(rows.length - limit) + " left",
            "",
            "link",
          )
        : "") ||
    empty(
      "No matching sessions",
      "Try a different keyword or clear your filters.",
    )
  );
}
function projectRow([p, count], i) {
  return `<div class="row">${dot(i)}${btn("project", label(p), p, "body ellipsis")}<span class="meta">${num(count)}</span></div>`;
}
function tabs(arr) {
  return (
    '<div class="tabs">' +
    arr.map((k) => btn("filter", k, k, k === filter ? "active" : "")).join("") +
    "</div>"
  );
}
function chart(arr, bars) {
  const y = (n) => 42 - (36 * n) / Math.max(1, ...arr),
    line = arr.map((n, i) => i * 16 + "," + y(n)).join(" ");
  return `<svg class="spark" viewBox="0 0 96 48" aria-hidden="true">${bars ? arr.map((n, i) => `<rect x="${i * 16}" y="${y(n)}" rx="3" width="10" height="${43 - y(n)}" fill="${i ? "#ade3d6" : "#2aaf95"}"/>`).join("") : `<polygon points="0,45 ${line} 96,45" fill="#efefff"/><polyline points="${line}" fill="none" stroke="#7073e8" stroke-width="2.6" stroke-linejoin="round"/>`}</svg>`;
}
let chosenGoal = "";
const goals = {
  find: [
    "sessions",
    "search",
    "Find a conversation",
    "Search across apps, including older chats.",
  ],
  group: [
    "projects",
    "projects",
    "Organize sessions",
    "Group related conversations by project.",
  ],
  tidy: [
    "sessions",
    "sessions",
    "Unbloat sidebars",
    "Keep recent work visible and older chats accessible.",
  ],
  space: [
    "care",
    "care",
    "Free up space",
    "See which temporary files you can safely review.",
  ],
  protect: [
    "vault",
    "vault",
    "Protect my history",
    "Make a backup and check that you can restore it.",
  ],
  auto: [
    "activity",
    "activity",
    "Automate checks",
    "Schedule a daily assessment and see past results.",
  ],
};
function goalChooser() {
  return (
    '<div class="title"><h2>Workspace tools</h2><div class="flex">' +
    (db.private
      ? btn("nav", "My sources", "connectors")
      : btn("nav", "Manage accounts", "connectors") +
        btn("import", "Import file")) +
    "</div></div>" +
    '<div class="goalGrid">' +
    Object.entries(goals)
      .map(([key, [, glyph, title, summary]]) =>
        btn(
          "goal",
          '<span class="goalIcon">' +
            icon(glyph, 21) +
            '</span><span class="goalBody"><b>' +
            title +
            "</b><small>" +
            summary +
            "</small></span>" +
            icon("arrow", 16),
          key,
          "goalCard",
        ),
      )
      .join("") +
    "</div>"
  );
}
function goalHint() {
  const task = goals[chosenGoal];
  if (!task || task[0] !== page || db.tour) return "";
  const samples = db.demo && ["find", "group"].includes(chosenGoal);
  const lead = {
    find: "Type a topic in the search box. Open a title to read it. History includes archived conversations.",
    group:
      "Choose Review matches to check suggested projects. Check the evidence before applying labels. Your project folders stay in place.",
    tidy: db.private
      ? "Open Details to review daily sidebar care. To try fictional chats, open the portable library and choose Home → Unbloat sidebars."
      : "Try Test safely with fictional chats. Quiet filters only this library. Choose apps is a separate pilot for disposable profiles and can change the original sidebar.",
    space:
      "Scan now measures temporary files without moving them. Review eligible groups before quarantine. Moving files on the same drive does not free space yet.",
    protect: db.private
      ? "Request a backup, check the latest archive and restore a copy to an empty folder. Keep the recovery key separately."
      : "Check backup space first. Protect folder needs the Restic backup program and a destination. Use Recover folder to test a copy before removing any original.",
    auto: "Review the latest run below. Daily assessment schedules a report for your saved plan. It does not enable automatic deletion or archiving.",
  }[chosenGoal];
  const next =
    samples || (chosenGoal === "auto" && db.needsSetup)
      ? btn(
          "nav",
          db.needsSetup ? "Set up my apps" : "Connect sources",
          db.needsSetup ? "discovery" : "connectors",
        )
      : chosenGoal === "tidy"
        ? db.private
          ? btn("library-window", "Open portable library")
          : btn("original-pilot", "Test safely")
        : "";
  return (
    '<div id="goalHint">' +
    icon(task[1], 21) +
    "<div><b>" +
    task[2] +
    "</b><small>" +
    (samples ? "Connect an app to get started. " : "") +
    lead +
    "</small></div>" +
    next +
    btn("dismiss-goal", icon("close", 16), "", "link", "Dismiss guidance") +
    "</div>"
  );
}
let examplesOpen = false,
  showSidebars = false,
  moreFilters = false;
let firstResults = false,
  toolsVisible = false;
let organizeNext = false;
function diskFindings(report) {
  const rows = Object.entries(report?.rows || {}).sort(
    (a, b) => b[1].ready - a[1].ready || b[1].total - a[1].total,
  );
  const ready = rows.filter(
    ([name, r]) =>
      Object.hasOwn(db.cleanable, name) &&
      !report.protected.includes(name) &&
      r.ready > 0,
  );
  const held = rows.filter(([, r]) => r.held > 0);
  const stored =
    report?.stored ?? held.reduce((total, [, r]) => total + r.held, 0);
  const total = ready.reduce((total, [, r]) => total + r.ready, 0);
  const errors = Math.max(
    report?.stats?.errors || 0,
    rows.reduce((sum, [, r]) => sum + (r.errors || 0), 0),
  );
  const skipped = Math.max(
    report?.action === "checkup" ? report.stats.skipped : 0,
    rows.reduce((sum, [, r]) => sum + (r.skip || 0), 0),
  );
  return {
    rows,
    ready,
    held,
    stored,
    total,
    errors,
    skipped,
    partial: !!(errors || skipped || report?.limited),
  };
}
function dailyReport(d) {
  const l = d.last;
  if (!l) return "";
  return esc(
    [
      l.date,
      l.chats != null ? "Archived in Shelf · " + l.chats : "",
      l.files != null ? "Quarantined · " + l.files : "",
    ]
      .filter(Boolean)
      .join("   /   "),
  );
}
function dailyEntry() {
  const d = db.daily;
  if (!d || db.tour) return "";
  const on = d.chats || d.group;
  const label =
    d.error ||
    d.alert ||
    ([d.last?.files, d.last?.chats].some((v) => typeof v === "string") && on)
      ? "Check settings"
      : !on
        ? "Off"
        : d.paused
          ? "Paused"
          : d.hour != null
            ? "Scheduled · " + String(d.hour).padStart(2, "0") + ":00"
            : d.chats && !d.matches
              ? "Waiting for profiles"
              : "On";
  return (
    '<div class="advice"><div><b>Daily care · ' +
    label +
    "</b><small>" +
    (d.error
      ? "Refresh to check your routine."
      : dailyReport(d) ||
        "Keep older chats out of the way and manage temporary files.") +
    "</small></div>" +
    btn("daily-open", on ? "Manage" : "Set up") +
    "</div>"
  );
}
function dailyDialog(message = "") {
  const d = db.daily;
  if (d.error)
    return popup(
      "<h2>Daily care unavailable</h2><p>Refresh and check your settings before trying again.</p>",
    );
  const on = d.chats || d.group;
  const options = d.groups
    .map(
      (g) =>
        '<option value="' +
        esc(g) +
        '" ' +
        (g === d.group ? "selected" : "") +
        ">" +
        cleanName(g) +
        " · " +
        size(care?.rows?.[g]?.ready || 0) +
        " found</option>",
    )
    .join("");
  popup(
    "<h2>Daily care</h2>" +
      (d.other
        ? "<p>Manage the schedule in the installation where you created it.</p>"
        : "") +
      (d.alert
        ? "<p role='alert'>The last background check failed. Check saved profiles and folder access, then save again.</p>"
        : "") +
      '<div class="dailyChoice"><label><b>When should Shelf run?</b><select id="dailyHour"><option value="">When I open or refresh Shelf</option>' +
      Array.from(
        { length: 24 },
        (_, i) =>
          '<option value="' +
          i +
          '" ' +
          (i === d.hour ? "selected" : "") +
          ">" +
          String(i).padStart(2, "0") +
          ":00 daily · even with Shelf closed</option>",
      ).join("") +
      "</select></label><small>Scheduled care uses Windows Task Scheduler while you are signed in. If you miss the hour, it checks again at sign-in and hourly. Times are local.</small>" +
      (d.temporary
        ? "<small>Save your chat profiles before scheduling chat organization. One-time connections stay private.</small>"
        : "") +
      "</div>" +
      (message ? '<p role="status"><b>' + esc(message) + "</b></p>" : "") +
      (d.paused
        ? "<p>Paused in Activity. Resume there to run daily care.</p>"
        : "") +
      (d.last
        ? '<div class="advice"><div><b>Last run</b><small>' +
          dailyReport(d) +
          "</small></div>" +
          (d.last.batch && d.last.batch === db.batch.undo
            ? btn("ops-undo", "Undo chat archive")
            : "") +
          "</div>"
        : "") +
      (d.week && d.last
        ? '<div class="dailyChoice"><b>Last 7 days</b><small>' +
          num(d.week.chats) +
          " archived · " +
          num(d.week.files) +
          " quarantined · " +
          size(d.week.raw) +
          " before compression, " +
          size(d.week.packed) +
          " in new archives. Disk space may differ.</small></div>"
        : "") +
      '<div class="dailyChoice"><b>Organize conversations</b>' +
      (d.available
        ? '<label><input type="checkbox" id="dailyChats" ' +
          (d.matches ? "checked" : "") +
          "> Archive chats inactive for more than " +
          num(db.dailyDays) +
          " days in Shelf</label><small>Up to 50 supported cards each day. " +
          num(db.dailyCount) +
          " eligible now. Find them in Archived. Your original apps stay unchanged.</small>"
        : "<p>Connect a live chat profile from Home to enable this.</p>") +
      (d.chats && !d.matches
        ? "<p>Connect your original profiles to continue. Saving here replaces the previous selection.</p>"
        : "") +
      '</div><div class="dailyChoice"><b>Clean up temporary files</b>' +
      (db.private
        ? "<p>This workspace manages cleanup separately. Review results in Clean up.</p>"
        : options
          ? '<label>Move old files to quarantine<select id="dailyGroup"><option value="">Keep files in place</option>' +
            options +
            "</select></label><small>Only matching files at least 7 days old in one folder. Up to 100 files and 64 MiB. Estimates may be partial. Restore in Clean up. No permanent deletion.</small>"
          : "<p>No eligible folders available. Check protection and retention settings in Clean up.</p>") +
      (d.group && !d.groups.includes(d.group)
        ? "<p>Unavailable or protected · " + cleanName(d.group) + "</p>"
        : "") +
      "</div>" +
      (on
        ? "<p>Turning off stops future runs. Undo or restore separately.</p>"
        : "") +
      '<div class="dailyButtons">' +
      btn("close", "Cancel") +
      (on && !d.other ? btn("daily-off", "Turn off") : "") +
      (!d.other && !d.paused && (d.available || options)
        ? btn(
            "daily-save",
            d.hour != null ? "Save schedule" : "Save and run now",
            "",
            "primary",
          )
        : "") +
      "</div>",
  );
}
let spaceReport;
function spaceStart() {
  popup(
    "<h2>Find wasted space</h2><p>Choose a local folder that holds projects or downloads. Shelf checks file sizes, dates and local Git settings. It leaves everything in place.</p>" +
      '<div class="dailyChoice"><label><input id="spaceCompare" type="checkbox">Compare file contents for exact copies</label><small>Optional. Reads eligible files locally, outside known projects. Checks larger files first, up to 512 files or 256 MiB. No upload.</small><label><input id="spaceDeep" type="checkbox">Scan a large folder</label><small>Raise the limit from 200,000 to 2 million files. Allow several minutes. For large scans, compare contents in a smaller folder separately.</small></div>' +
      '<div class="dailyButtons">' +
      btn("close", "Cancel") +
      (spaceReport ? btn("space-results", "Last results") : "") +
      btn("space-sample", "Try sample files") +
      btn("space-scan", "Choose folder and scan", "", "primary") +
      "</div>",
  );
}
function spaceResults() {
  const r = spaceReport;
  const types = {
    copies: [
      "Matching files",
      "Contents matched. Keep at least one copy and check where each file is used.",
    ],
    packages: [
      "Installed packages",
      "A dependency list and lockfile are nearby. Verify you can reinstall these packages before removing anything.",
    ],
    related: [
      "Related Git projects",
      "These folders share a Git origin. Check local edits, branches and unpublished commits before archiving.",
    ],
    quiet: [
      "Quiet projects",
      "No measured file changed in 60 days. Confirm the project is retired and test its backup first.",
    ],
    loose: [
      "Possible leftovers",
      "An old copy, temporary file or incomplete download outside a recognized project. Check its owner before removal.",
    ],
  };
  const counts = Object.keys(types)
    .map((k) => [k, r.items.filter((x) => x.kind === k).length])
    .filter((x) => x[1]);
  popup(
    '<h2>Disk review</h2><p class="spacePath">' +
      esc(r.root) +
      "</p><p>" +
      num(r.files) +
      " files checked · " +
      size(r.allocated) +
      " measured on disk · Nothing changed</p>" +
      '<div class="dailyChoice"><b>' +
      (r.compare
        ? size(r.potential) + " in extra matching copies"
        : "File contents were not compared") +
      "</b><small>" +
      (r.compare
        ? num(r.compared) +
          " files compared. Estimate keeps the largest allocation per match. Actual savings may differ."
        : "Turn on content comparison to estimate the size of duplicate files.") +
      " Other groups may overlap. Their sizes are for review only.</small></div>" +
      (r.skipped ||
      r.errors ||
      r.unknown ||
      r.capped ||
      r.limited ||
      r.changed ||
      r.omitted
        ? '<p role="status">Partial coverage · ' +
          num(r.skipped) +
          " boundaries skipped, including protected locations · " +
          num(r.errors + r.changed) +
          " read errors · " +
          num(r.unknown) +
          " sizes unknown" +
          (r.capped ? " · file limit reached, scan a smaller folder" : "") +
          (r.limited ? " · comparison limit reached" : "") +
          (r.omitted ? " · " + num(r.omitted) + " more findings omitted" : "") +
          ".</p>"
        : "") +
      '<div class="dailyButtons">' +
      btn("space-start", "Scan another folder") +
      btn("close", "Done", "", "primary") +
      "</div>" +
      (counts.length
        ? '<div class="spaceFilters">' +
          btn("space-type", "Largest first", "all", "link") +
          counts
            .map(([k, n]) =>
              btn("space-type", types[k][0] + " (" + n + ")", k, "link"),
            )
            .join("") +
          "</div>"
        : "<p>No review candidates in the files checked.</p>") +
      r.items
        .map(
          (x, i) =>
            '<details class="spaceItem" data-kind="' +
            x.kind +
            '" ' +
            (i === 0 ? "open" : "") +
            "><summary>" +
            size(x.size) +
            " · " +
            types[x.kind][0] +
            " · " +
            esc(x.paths[0].split(/[\\/]/).pop()) +
            "</summary><p>" +
            types[x.kind][1] +
            "</p>" +
            x.paths
              .map(
                (p, j) =>
                  '<div class="advice"><div class="spacePath">' +
                  esc(p) +
                  "</div>" +
                  (r.sample
                    ? ""
                    : btn("space-show", "Show folder", i + "-" + j)) +
                  "</div>",
              )
              .join("") +
            "</details>",
        )
        .join(""),
  );
}
function workspaceCheck() {
  const { ready, stored, total, partial } = diskFindings(care);
  const b = db.batch;
  const unassigned = active.filter((r) => r.project === "Unassigned").length;
  const actions = [];
  const add = (title, reason, action, label, value = "") =>
    actions.push({ title, reason, action, label, value });
  if (stored && db.expiry)
    add(
      size(stored) + " in quarantine",
      "Daily cleanup can remove items after seven days. Check for files you need back.",
      "check-held",
      "Review quarantine",
    );
  const reviewFiles = () => {
    const [name, row] = ready[0];
    add(
      size(total) + " in old caches or logs",
      "Largest group · " +
        cleanName(name) +
        " · " +
        size(row.ready) +
        ". Actual space savings may be smaller.",
      "check-files",
      "Review largest group",
      name,
    );
  };
  if (total >= 100000000) reviewFiles();
  if (!db.demo && b.suggestions.length)
    add(
      num(b.suggestions.length) +
        (b.suggestions.length === 1
          ? " suggested project match"
          : " suggested project matches"),
      "Review the evidence before labeling chats in Shelf. Folders stay in place.",
      "ops-review",
      "Review matches",
      "assign",
    );
  if (ready.length && total < 100000000) reviewFiles();
  if (!db.demo && unassigned)
    add(
      num(unassigned) +
        (unassigned === 1 ? " chat needs" : " chats need") +
        " a project",
      "Start with active conversations that have no project label.",
      "ops-unassigned",
      "Assign projects",
    );
  if (!db.demo && b.archive.length)
    add(
      num(b.archive.length) +
        (b.archive.length === 1 ? " inactive chat" : " inactive chats"),
      "These conversations have been inactive for more than seven days. Review before archiving.",
      "ops-review",
      "Review inactive",
      "shelve",
    );
  const growth = (db.disk?.groups || [])
    .filter((g) => g[3] >= 100000000)
    .sort((a, b) => b[3] - a[3])[0];
  if (growth)
    add(
      "A folder grew by " + size(growth[3]),
      "Largest recorded increase between " +
        date(db.disk.start) +
        " and " +
        date(db.disk.end) +
        (db.disk.errors ? " · Partial data." : ".") +
        " Check what changed before deciding what to keep.",
      "nav",
      "View storage",
      "storage",
    );
  if (!care || partial)
    add(
      !care ? "Disk check unavailable" : "Partial disk check",
      !care
        ? "Try a manual scan to inspect known folders."
        : "Some paths were skipped or the quick check reached its limit. A full check of known folders may take several minutes.",
      "nav",
      "See scan options",
      "care",
    );
  if (db.demo)
    add(
      "Check your conversations",
      "Review project matches and inactive chats in accounts you authorize.",
      "organize-connect",
      "Review conversations",
    );
  if (stored && !db.expiry)
    add(
      size(stored) + " in quarantine",
      "Automatic removal is off. Review files you might want to restore.",
      "check-held",
      "Review quarantine",
    );
  const item = ({ title, reason, action, label, value }, i) =>
    '<div class="advice"><div><b>' +
    title +
    "</b><small>" +
    reason +
    "</small></div>" +
    btn(action, label, value, i === 0 ? "primary" : "secondary") +
    "</div>";
  return (
    '<section class="checkup" aria-label="Workspace check"><div class="checkTitle"><b>' +
    (actions.length
      ? "Start here"
      : "No actions suggested for the items checked") +
    "</b>" +
    "<small>" +
    (care
      ? (partial ? "Partial check" : "Checked") + " · " + date(care.time)
      : "Check unavailable") +
    "</small>" +
    btn("recheck", "Check again", "", "link") +
    "</div>" +
    actions.slice(0, 2).map(item).join("") +
    (actions.length > 2
      ? "<details><summary>" +
        num(actions.length - 2) +
        " more to review</summary>" +
        actions
          .slice(2)
          .map((r, i) => item(r, i + 2))
          .join("") +
        "</details>"
      : "") +
    '<small class="scope">' +
    (care?.action === "checkup"
      ? num(care.folders) +
        " cache and log folder" +
        (care.folders === 1 ? "" : "s") +
        " checked"
      : "Known folders") +
    " · " +
    (db.demo ? "No chats connected" : "Loaded chats only") +
    " · Check only</small>" +
    (!db.tour
      ? '<div class="advice"><div><b>What is taking up space?</b><small>Check for duplicate files, related projects and old downloads.</small></div>' +
        btn("space-start", "Find wasted space") +
        "</div>"
      : "") +
    dailyEntry() +
    "</section>"
  );
}
function mainTasks() {
  const task = (target, glyph, title, sub) =>
    btn(
      "nav",
      '<span class="taskIcon">' +
        icon(glyph, 24) +
        "</span><span><b>" +
        title +
        "</b><small>" +
        sub +
        "</small></span>" +
        icon("arrow", 17),
      target,
      "mainTask",
    );
  return (
    "<h1>Workspace check</h1>" +
    workspaceCheck() +
    '<div class="mainTasks">' +
    task(
      "projects",
      "projects",
      "Organize",
      "Group chats, tidy sidebars and compare files.",
    ) +
    task(
      "care",
      "care",
      "Clean up",
      "Review old caches and logs before moving them.",
    ) +
    "</div>"
  );
}
function searchStart() {
  return (
    mainTasks() +
    '<div class="topicSearch"><input type="search" id="topic" maxlength="256" aria-label="Search your conversations" placeholder="Find a chat by topic or project" autocomplete="off" spellcheck="false" value="' +
    esc(q.value) +
    '">' +
    btn("search-topic", "Search", "", "primary") +
    "</div>" +
    "<small>Search titles, projects and previews. You can search messages from the results.</small>"
  );
}
function showMatches(query, data) {
  if (data) set(data);
  if (organizeNext) {
    organizeNext = false;
    reset("projects");
    draw();
    $("content").querySelector("h1")?.focus();
    return;
  }
  reset("sessions");
  firstResults = !!db.connected;
  filter = "History";
  q.value = query;
  draw();
  q.focus();
}
async function searchTopic() {
  const query = $("topic")?.value.trim() || "";
  q.value = query;
  if (!db.demo) return showMatches(query);
  if (!db.needsSetup) {
    try {
      const saved = await api("connector-list");
      const ids = saved.profiles.filter((p) => p.enabled).map((p) => p.id);
      if (ids.length) {
        const data = await api("connector-open", { ids, limit: 250 });
        if (!data.empty) return showMatches(query, data);
      }
    } catch {
      return popup(
        "<h2>Check your saved accounts</h2><p>One or more accounts could not be opened. Your search is still here.</p>" +
          btn("pick-apps", "Choose accounts", "", "primary") +
          btn("close", "Back"),
      );
    }
  }
  return pickApps();
}
function welcome() {
  return (
    '<section class="welcome">' +
    document
      .querySelector(".brand svg")
      .outerHTML.replaceAll("shelfTile", "welcomeTile") +
    searchStart() +
    '<div class="flex">' +
    btn("pick-apps", "Choose accounts", "", "link") +
    btn("try-examples", "Try a sample chat", "", "link") +
    btn("tools", toolsVisible ? "Fewer options" : "More options", "", "link") +
    "</div>" +
    (toolsVisible
      ? '<div class="flex">' +
        btn("nav", "Import a ChatGPT export", "connectors", "link") +
        btn("import", "Open a local file", "", "link") +
        btn("nav", "Settings", "settings", "link") +
        "</div>"
      : "") +
    "</section>"
  );
}
function preferencesPage() {
  const entry = (key, title, info) =>
    line(
      title,
      info,
      btn("nav", icon("arrow"), key, "secondary", "Open " + title),
    );
  return (
    heading(
      "Settings",
      "Manage your apps, protect your history and check disk space.",
    ) +
    panel(
      "Your conversations",
      entry(
        "connectors",
        "Connected apps",
        "Read selected chats, import an export or disconnect.",
      ) +
        line(
          "Unbloat sidebars",
          "Choose what stays visible and review any changes to the original app.",
          btn("goal", "Review", "tidy"),
        ) +
        entry("vault", "Backups", "Protect a folder or restore a saved copy."),
    ) +
    panel(
      "Maintenance",
      entry(
        "activity",
        "Scheduled checks",
        "See what ran and set a daily report.",
      ) + entry("storage", "Disk usage", "Compare folder sizes over time."),
    ) +
    '<details class="advanced"><summary>Advanced settings</summary>' +
    entry(
      "discovery",
      "Setup",
      "Change profiles, computers, drives or backup locations.",
    ) +
    entry(
      "assessment",
      "Assessment",
      "Inspect a folder, compare files or check Git copies.",
    ) +
    entry("review", "File review", "Review older files without moving them.") +
    "</details>"
  );
}
async function pickApps() {
  let result;
  try {
    result = await api("quick-options");
  } catch {
    return popup(
      "<h2>Could not check your apps</h2><p>Check folder access or open an exported conversation.</p>" +
        btn("go-setup", "Check settings") +
        btn("close", "Back"),
    );
  }
  const profiles = result.profiles;
  const tools = [...new Set(profiles.map((p) => p.tool))].sort(
    (a, b) => Number(b === "T3") - Number(a === "T3") || a.localeCompare(b),
  );
  if (!tools.length)
    return popup(
      "<h2>No local chats detected</h2><p>Open Claude, Codex or T3 on this computer and try again. For ChatGPT, use a conversation export.</p>" +
        btn("pick-apps", "Check again", "", "primary") +
        btn("go-import", "Import ChatGPT chats") +
        btn("close", "Back"),
    );
  popup(
    '<h2>Which accounts can Shelf read?</h2><p>Choose any combination. Only checked accounts will be read on this computer.</p><div class="choices">' +
      tools
        .map((tool) => {
          const items = profiles.filter((p) => p.tool === tool);
          const hint =
            tool === "Claude Desktop"
              ? "Titles only"
              : tool === "T3"
                ? "Local chats"
                : "Up to 250 recent files per account";
          const options = items
            .map(
              (p) =>
                '<div class="choice"><label><input type="checkbox" data-quick="' +
                esc(p.id) +
                '">' +
                (items.length === 1 ? mark(tool) : "") +
                "<span><b>" +
                esc(items.length === 1 ? tool : p.profile) +
                "</b><small>" +
                esc(
                  items.length === 1
                    ? (p.profile === "Default" ? "" : p.profile + " · ") + hint
                    : hint,
                ) +
                '</small></span></label><details><summary>Folder</summary><small class="wrap">' +
                esc(p.path) +
                "</small></details></div>",
            )
            .join("");
          return items.length === 1
            ? options
            : '<details class="accounts"><summary>' +
                mark(tool) +
                esc(tool) +
                " · " +
                items.length +
                " accounts</summary>" +
                options +
                "</details>";
        })
        .join("") +
      "</div>" +
      (result.issues ? note("Some folders were unavailable.") : "") +
      "<p>Only selected chats are read. By default this is for one visit. Your original chats stay unchanged.</p>" +
      (db.needsSetup
        ? '<label><input type="checkbox" id="saveQuick"> Remember these accounts on this computer</label>'
        : "") +
      '<p role="alert" id="quickError"></p><div class="flex">' +
      btn(
        "open-apps",
        organizeNext
          ? "Review my chats"
          : q.value.trim()
            ? "Search selected accounts"
            : "Show my chats",
        "",
        "primary",
      ) +
      btn("close", "Back") +
      btn("go-import", "I used ChatGPT", "", "link") +
      "</div>",
  );
}
async function openApps() {
  const ids = Array.from(
    modal.querySelectorAll("[data-quick]:checked"),
    (e) => e.dataset.quick,
  );
  if (!ids.length) {
    $("quickError").textContent = "Choose at least one profile.";
    return;
  }
  let result;
  try {
    result = await api($("saveQuick")?.checked ? "quick-open" : "quick-once", {
      ids,
      limit: 250,
    });
  } catch {
    if (modal.open) modal.close();
    set(await api("load"));
    draw();
    return popup(
      "<h2>Could not open those conversations</h2><p>Check that the app is installed and its folder is accessible. Try selecting one account.</p>" +
        btn("pick-apps", "Choose another app"),
    );
  }
  modal.close();
  if (result.empty) {
    set(await api("load"));
    draw();
    return popup(
      "<h2>No conversations found</h2>" +
        "<p>Try another account or choose a different app.</p>" +
        (result.notice
          ? "<details><summary>Details</summary>" +
            note(result.notice) +
            "</details>"
          : "") +
        btn("pick-apps", "Choose another app"),
    );
  }
  showMatches(q.value, result);
}
function home() {
  if (db.demo && !db.tour) return welcome();
  if (db.tour)
    return (
      heading(
        "Explore example conversations",
        "Practice with fictional conversations. Nothing here changes your files.",
        examplesOpen
          ? btn("exit-examples", "Exit examples", "", "primary")
          : "",
      ) +
      panel(
        "Your first five minutes",
        line(
          "1   Find the release plan",
          "Search for release. Look for Atlas in three different tools.",
          btn("tour-search", "Try search", "", "primary"),
        ) +
          line(
            "2   Follow the work",
            "Open Plan the release checklist. Choose Related timeline to see earlier work.",
            btn("detail", "Open the plan", 0),
          ) +
          line(
            "3   Keep a conversation handy",
            "Click a star beside a result. Open Favorites to check it.",
            btn("tour-stars", "See favorites"),
          ) +
          line(
            "4   Explore safely",
            "Learn what the full workspace reads before connecting your own files.",
            btn("tour-next", "Next steps"),
          ),
      ) +
      note(
        "This guided tour resets when closed. Only fictional examples are available. Select Home to return here.",
      )
    );

  const d = db.disk,
    ratio = Math.round(100 * (1 - d.free / d.total)),
    days = Array(7).fill(0);
  for (let r of active) {
    let i = 6 - Math.floor((Date.now() / 1000 - r.time) / 86400);
    if (i >= 0 && i < 7) days[i]++;
  }
  const card = (k, title, n, sub, spark, color = "") =>
    btn(
      "nav",
      `<div class="statHead"><span class="badgeIcon" style="${color}">${icon(k)}</span>${title}</div><span class="number">${n}</span><small>${sub}</small>${spark}`,
      k,
      "card",
    );
  let cards =
    card(
      "sessions",
      "Active sessions",
      num(active.length),
      num(days.reduce((a, b) => a + b)) + " in the last 7 days",
      chart(days),
    ) +
    card(
      "projects",
      "Projects",
      num(groups.length),
      "With active sessions",
      chart(
        groups.slice(0, 6).map((x) => x[1]),
        true,
      ),
      "background:#def7ef;color:#108570",
    ) +
    card(
      "storage",
      "Free space",
      size(d.free).replace(" ", " <em>") + "</em>",
      ratio + "% of drive used",
      `<svg class="spark" viewBox="0 0 96 62"><g transform="rotate(-90 64 30)" fill="none" stroke-width="7"><circle cx="64" cy="30" r="24" stroke="#edeef6"/><circle cx="64" cy="30" r="24" stroke="#8b70df" pathLength="100" stroke-dasharray="${ratio} 100" stroke-linecap="round"/></g></svg>`,
      "color:#8356c6;background:#f2eaff",
    );
  const sources = group(active, "source")
    .slice(0, 5)
    .map(
      ([s, n], i) =>
        `<div class="between"><span>${source(s)}</span>${num(n)}</div><div class="meter"><i style="width:${(100 * n) / active.length}%;--c:${tint[i]}"></i></div>`,
    )
    .join("");
  const recent =
    filter === "Favorites"
      ? ordered.filter((r) => r.star && !r.hidden && !r.mirror)
      : filter === "Running"
        ? active.filter((r) => r.running)
        : active;
  return (
    '<section class="homeSearch">' +
    searchStart() +
    "</section>" +
    '<details class="advanced workspaceMore"><summary>More tools and workspace statistics</summary>' +
    goalChooser() +
    '<div class="cards">' +
    cards +
    '</div></details><div class="columns">' +
    panel(
      "Recent conversations",
      tabs(["Active", "Favorites", "Running"]) +
        (recent
          .slice(0, 9)
          .map((r) => row(r))
          .join("") || empty("No sessions in this view")),
      btn("all", "View all " + icon("arrow", 15), "", "link"),
    ) +
    '<div class="stack">' +
    panel(
      "By source",
      '<div class="chart">' + (sources || "No active sessions") + "</div>",
      "",
      true,
    ) +
    panel(
      "Top projects",
      groups.slice(0, 5).map(projectRow).join(""),
      btn("nav", "View all", "projects", "link"),
      true,
    ) +
    "</div></div>"
  );
}

function sessions() {
  const time = page === "timeline",
    terms = fold(q.value).split(/\s+/);
  let rows = related
    ? [...related.keys()]
        .map((i) => db.rows[i])
        .filter(
          (r) =>
            related.get(r.uid) === "Selected" ||
            (!r.hidden &&
              !r.mirror &&
              !r.auto &&
              !["turn", "archive"].includes(r.kind)),
        )
    : filter === "Active"
      ? active
      : ordered.filter(
          (r) =>
            ({
              Favorites: r.star && !r.hidden && !r.mirror,
              Running: r.running && !r.hidden && !r.mirror && !r.auto,
              Quiet: r.quiet && !r.hidden,
              Archived:
                (r.archived || r.shelved) && !r.mirror && !r.auto && !r.hidden,
              Hidden: r.hidden,
              Automations: r.auto,
              History:
                !r.hidden &&
                !r.auto &&
                !r.mirror &&
                !["turn", "archive"].includes(r.kind),
              Notes: r.kind === "turn",
              Copies: r.mirror,
              Backups: r.kind === "archive",
              Unassigned: active.includes(r) && r.project === "Unassigned",
            })[filter] && terms.every((w) => r.search.includes(w)),
        );
  rows = rows.filter(
    (r) =>
      (related || terms.every((w) => r.search.includes(w))) &&
      (!origin || origin === r.source) &&
      (!project || project === r.project),
  );
  if (time) {
    rows.sort((a, b) => b.time - a.time);
    if (reverse) rows.reverse();
  }
  if (firstResults && db.connected && !time && !related) {
    return (
      heading(
        rows.length ? "Pick a chat to open" : "No matching chats",
        q.value
          ? rows.length
            ? "Select a title to see the conversation."
            : "Try another word or clear the search."
          : "Here are your most recent chats. Search above to find an older one.",
      ) +
      (rows.length
        ? panel(
            q.value ? "Recent matches" : "Recent chats",
            rows
              .slice(0, 5)
              .map((r) => row(r))
              .join(""),
          )
        : "") +
      '<div class="flex resultActions">' +
      btn("all-chats", q.value ? "Show all matches" : "Browse all chats") +
      btn("switch-app", "Change accounts") +
      (q.value.length >= 3 ? btn("full", "Search inside chats") : "") +
      "</div>"
    );
  }
  const selector = (k, val, all, items) =>
    `<select aria-label="${all}" id="${k}"><option value="">${all}</option>${items.map(([s]) => `<option value="${esc(s)}" ${val === s ? "selected" : ""}>${k === "origin" ? source(s) : label(s)}</option>`).join("")}</select>`;
  return (
    heading(
      names[page],
      time
        ? "Search for a topic, then follow it by date across apps. Similar titles can belong to different conversations."
        : db.private
          ? "Search for a word you remember. Choose History to include older conversations."
          : "Open a conversation to read it or assign a project.",
      time
        ? btn("sort", reverse ? "Oldest first ↑" : "Newest first ↓")
        : db.private
          ? btn("companion", "Open remote dashboard ↗")
          : db.tour
            ? btn("nav", "Return to tour", "home")
            : db.demo
              ? btn("pick-apps", "Choose accounts", "", "primary")
              : btn("nav", "Manage apps", "connectors"),
    ) +
    (!time && !related && !q.value && !db.tour
      ? btn(
          "sidebars",
          showSidebars ? "Hide sidebar settings" : "Unbloat sidebars",
          "",
          "link",
        )
      : "") +
    (!time && !related && !q.value && showSidebars
      ? sidebarPanel() + originalQuestion(true)
      : "") +
    (time && !related && !q.value
      ? '<div class="filters">' +
        groups
          .slice(0, 4)
          .map(([s]) => btn("project", esc(s), s))
          .join("") +
        "</div>"
      : "") +
    '<div class="filters">' +
    selector("origin", origin, "All sources", group(ordered, "source")) +
    selector("project", project, "All projects", group(ordered, "project")) +
    btn("reset", "Reset", "", "link") +
    (db.connected && q.value.trim().length >= 3
      ? btn(
          "full",
          "Search messages",
          "",
          "secondary",
          "Up to 120,000 characters per session. Cards have no message text.",
        )
      : "") +
    (db.private && q.value.trim().length >= 3
      ? btn("full", "Search full text") + btn("semantic", "Find by meaning")
      : "") +
    "</div>" +
    (related
      ? ""
      : '<p class="explain">' +
        ({
          Active:
            "Open conversations only. History includes archived conversations.",
          History:
            "Conversations across all dates, including archived sessions.",
          Notes:
            "Individual excerpts from your activity log. These are not separate chats.",
          Copies:
            "Extra records of the same conversation. Keep them for reference.",
          Backups: "Recovery records. Open Backups to restore files.",
          Unassigned:
            "Assign a project or review a name found in the title. Only your Shelf labels change.",
          Automations:
            "Background jobs and planning prompts created by AI tools.",
          Hidden: "Items hidden in Shelf. Open one to bring it back.",
        }[filter] || "") +
        "</p>") +
    panel(
      num(rows.length) +
        " " +
        (related
          ? "matches"
          : {
              Notes: "activity notes",
              Copies: "linked copies",
              Backups: "backup records",
              Automations: "background tasks",
              Unassigned: "to organize",
            }[filter] || (rows.length === 1 ? "session" : "sessions")),
      (related
        ? ""
        : tabs([
            "Active",
            "History",
            "Favorites",
            ...(db.sidebar?.enabled ? ["Quiet"] : []),
            ...(moreFilters
              ? [
                  "Unassigned",
                  "Running",
                  "Archived",
                  "Hidden",
                  "Automations",
                  "Notes",
                  "Copies",
                  "Backups",
                ]
              : []),
          ]) +
          (!db.tour
            ? btn(
                "more-filters",
                moreFilters ? "Fewer filters" : "More filters",
                "",
                "link",
              )
            : "")) + list(rows),
      related
        ? btn("reset", "Clear results")
        : btn(
            "nav",
            time ? "Conversations" : "Timeline",
            time ? "sessions" : "timeline",
            "link",
          ),
    )
  );
}
function organizeOverview() {
  const b = db.batch,
    unassigned = active.filter((r) => r.project === "Unassigned").length;
  const entry = (title, info, action, label, key = "", main = false) =>
    line(title, info, btn(action, label, key, main ? "primary" : "secondary"));
  const choices = db.demo
    ? entry(
        "Start with your conversations",
        "Check for chats without a project and older chats to archive. Only accounts you authorize are read.",
        "organize-connect",
        "Review conversations",
        "",
        true,
      )
    : entry(
        num(b.suggestions.length) + " suggested project matches",
        db.projectReady
          ? "Check the proposed project for each conversation. Labels only change in Shelf."
          : "Set a project folder so Shelf can suggest matches.",
        "ops-review",
        "Review matches",
        "assign",
        !!b.suggestions.length,
      ) +
      entry(
        num(unassigned) + " active chats without a project",
        "Choose a project for an individual conversation.",
        "ops-unassigned",
        "Assign projects",
        "",
        !b.suggestions.length && !!unassigned,
      ) +
      entry(
        num(b.archive.length) + " inactive chats eligible for archiving",
        "Review chats inactive for more than seven days. You can find them again in Shelf under Archived.",
        "ops-review",
        "Review inactive",
        "shelve",
      ) +
      entry(
        "Unbloat sidebars",
        "Keep recent work visible. Changes to an original app require a separate review.",
        "goal",
        "Review sidebars",
        "tidy",
      ) +
      (b.undo
        ? entry(
            "Undo last batch",
            "Reverse your last group of Shelf labels or archives.",
            "ops-undo",
            "Undo last batch",
          )
        : "");
  return (
    panel("Conversations", choices) +
    panel(
      "Files and project folders",
      entry(
        "Duplicate files",
        "Compare the contents of files in a folder. Matching files stay in place.",
        "ops-compare",
        "Compare files",
      ) +
        entry(
          "Working copies",
          "Check for related Git projects. A copy may contain work you have not published.",
          "ops-repos",
          "Check copies",
        ) +
        entry(
          "Older files",
          "Review paths, dates and sizes without moving files.",
          "nav",
          "Review files",
          "review",
        ),
    )
  );
}
function projects() {
  return (
    heading(
      "Organize",
      "Start with conversations or check a folder. Project labels never move your files.",
      db.projectReady
        ? btn("new", icon("add") + " New project")
        : btn("root", "Set project folder"),
    ) +
    organizeOverview() +
    (!db.private && db.projectReady
      ? line(
          "Default folder",
          "Choose where to create future projects.",
          btn("root", "Set project folder"),
        )
      : "") +
    '<div class="columns">' +
    panel(
      "Project folders",
      db.folders
        .map(
          (d, i) =>
            `<div class="row"><span class="badgeIcon">${icon("projects")}</span>${btn("project", '<strong class="ellipsis">' + esc(d.name) + '</strong><small class="ellipsis" title="' + esc(d.path) + '">' + label(d.category) + " · " + esc(d.path) + "</small>", d.name, "body")}${d.launchPath ? btn("course", "Open site", i) : ""}${btn("folder", "Folder ↗", i)}</div>`,
        )
        .join("") ||
        empty(
          db.projectReady
            ? "No projects here yet"
            : "Choose a home for your projects",
          db.projectReady
            ? "Choose New project to create your first folder."
            : "Set a project folder before creating a project. You can still group conversations now.",
        ),
    ) +
    panel(
      "Conversations by project",
      group(
        ordered.filter(
          (r) =>
            !r.mirror &&
            !r.auto &&
            !r.hidden &&
            !["archive", "turn"].includes(r.kind),
        ),
        "project",
      )
        .map(projectRow)
        .join(""),
      "",
      true,
    ) +
    "</div>"
  );
}
function storage() {
  const d = db.disk;
  let html = heading(
    "Storage",
    size(d.free) + " free of " + size(d.total) + " on your home drive.",
    db.private
      ? btn("storage", "Refresh readings")
      : btn("measure", "Measure folder", "", "primary"),
  );
  html += panel(
    "Disk activity",
    `<div class="chart"><div class="meter"><i style="width:${100 * (1 - d.free / d.total)}%"></i></div><p>${d.measures === 2 ? date(d.start) + " → " + date(d.end) + " · " + (d.delta > 0 ? "+" : "") + size(d.delta) + " free space change" : "Two measurements of the same folders are needed to show changes. " + (d.end ? "Last reading " + date(d.end) : "")}</p></div>`,
    btn("nav", "Review cleanup →", "care", "link"),
  );
  html +=
    "<p>File sizes can differ from space used on disk. Other apps also affect free space. " +
    num(d.errors) +
    " read errors or unavailable items.</p>";
  for (let key of ["groups", "files"])
    if (d[key])
      html +=
        "<section>" +
        panel(
          key === "groups" ? "Folder changes" : "File changes",
          d[key]
            .slice(0, limit)
            .map(
              ([p, a, b, c]) =>
                `<div class="row"><div class="body" style="overflow-wrap:anywhere">${esc(p)}<small>${size(a)} → ${size(b)}</small></div><b>${c == null ? (a == null ? "Entered list" : "Left list") : (c > 0 ? "+" : "") + size(c)}</b></div>`,
            )
            .join("") || empty("No changes"),
          d[key].length > limit ? btn("more", "Show more") : "",
        ) +
        "</section>";
  return html;
}
const cleanName = (s) =>
  esc(
    s
      .replace("Empresa", "Work")
      .replace("logs técnicos", "technical logs")
      .replace("logs rotativos", "rotating logs")
      .replace("compilação", "build cache")
      .replace("temporários", "temporary files")
      .replace("prévia", "preview")
      .replace("histórico", "history")
      .replace("máquina virtual pessoal", "personal virtual machine")
      .replace("máquina virtual empresa", "work virtual machine")
      .replace("sessões", "sessions")
      .replace("projetos e cópias Git", "projects and Git copies")
      .replace("cache dos plugins", "plugin cache")
      .replace("dados", "data")
      .replace("pacotes", "packages")
      .replace("conversas", "conversations"),
  );
function protectedGroupText(group) {
  return care.protected.includes(group)
    ? "<br>Matching files can be included in future cleanups."
    : "<br>Leave this group out of future cleanups.";
}
function cleanup() {
  const scanned = !!care?.time;
  const { rows, ready, held, stored, total, errors, skipped, partial } =
    diskFindings(care);
  const protectedGroup = (s) => (care?.protected || []).includes(s);
  const other = rows.filter((x) => !ready.includes(x));
  const expiry = db.expiry
    ? "Daily cleanup may discard quarantined files after seven days. Restore them before then."
    : "Automatic removal is off. Files stay in quarantine until you restore them or change retention.";
  const protect = (s) =>
    btn("protect", protectedGroup(s) ? "Remove protection" : "Protect", s);
  const entry = (s, info, actions) =>
    '<div class="row"><div class="body wrap"><b>' +
    cleanName(s) +
    "</b><small>" +
    info +
    "</small></div>" +
    actions +
    "</div>";
  return (
    heading(
      "Clean up",
      "Check known AI cache and log folders on this computer. Scanning does not move or delete files.",
      btn(
        "scan",
        care?.action === "checkup"
          ? "Scan known folders"
          : scanned
            ? "Scan again"
            : "Scan temporary files",
        "",
        ready.length ? "secondary" : "primary",
      ),
    ) +
    (!scanned
      ? panel(
          "How it works",
          line(
            "1. Scan",
            "See which old caches and logs match a cleanup rule. No account connection needed.",
          ) +
            line(
              "2. Review",
              "Inspect a group and examples of its files. Protect anything you want to keep.",
            ) +
            line(
              "3. Move to quarantine",
              "Only after confirmation. Files are compressed on this drive, so the space recovered can be smaller than the file size.",
            ) +
            note(expiry),
        )
      : '<p class="explain">Last check · ' +
        date(care.time) +
        " · " +
        size(care.free) +
        " free on this drive at that time</p>" +
        (partial
          ? note(
              (care.limited
                ? "Quick check limit reached · "
                : "Incomplete check · ") +
                num(errors) +
                " errors · " +
                num(skipped) +
                " items skipped. Results cover only the files checked.",
            )
          : "") +
        panel(
          ready.length
            ? size(total) + " to review"
            : "No eligible groups in this report",
          ready.length
            ? '<p class="explain">This is the size of eligible files, not a promise of free space. Review each group before moving it.</p>' +
                ready
                  .map(([s, r], i) =>
                    entry(
                      s,
                      size(r.ready) +
                        " eligible · at least " +
                        db.cleanable[s] +
                        " days old · " +
                        size(r.total) +
                        " total",
                      protect(s) +
                        btn(
                          "clean",
                          "Review files",
                          s,
                          i === 0 ? "primary" : "secondary",
                        ),
                    ),
                  )
                  .join("")
            : '<p class="explain">Scan again to check for changes or inspect a folder below.</p>',
        ) +
        panel(
          "Quarantine · " + size(stored),
          note(expiry) +
            (care.stored != null && stored > 0
              ? line(
                  "Check stored files",
                  "Read the group details before choosing what to restore.",
                  btn("check-held", "Review quarantine"),
                )
              : held
                  .map(([s, r]) =>
                    entry(
                      s,
                      size(r.held) + " stored on this drive",
                      db.rules.includes(s)
                        ? btn("restore", "Restore", s)
                        : "Review manually",
                    ),
                  )
                  .join("") ||
                '<p class="explain">No quarantined files reported.</p>'),
        ) +
        '<details class="advanced tools"><summary>Protected and other folders (' +
        other.length +
        ")</summary>" +
        other
          .map(([s, r]) =>
            entry(
              s,
              size(r.total) +
                " total · " +
                (protectedGroup(s)
                  ? "Protected"
                  : Object.hasOwn(db.cleanable, s)
                    ? "No eligible files"
                    : "Measured only") +
                (r.errors ? " · " + r.errors + " errors" : ""),
              db.rules.includes(s) ? protect(s) : "",
            ),
          )
          .join("") +
        "</details>") +
    panel(
      "What else is taking up space?",
      line(
        "Duplicate files",
        "Compare a folder without removing any files.",
        btn("ops-compare", "Compare files"),
      ) +
        line(
          "Folder sizes",
          "Inspect a folder for large files and items to keep.",
          btn("ops-folder", "Inspect folder"),
        ) +
        line(
          "Disk usage",
          "Review changes over time.",
          btn("nav", "View storage", "storage"),
        ),
    )
  );
}
function review() {
  let rows = report?.review || [];
  return (
    heading(
      "File review",
      "Review older files by path, size and age. Nothing on this page moves or deletes them.",
      db.private
        ? btn("review", "Load latest report")
        : btn("report", "Open report") +
            btn("review", "Inspect folder", "", "primary"),
    ) +
    panel(
      report
        ? num(rows.length) + " candidates · " + date(report.time)
        : "Review queue",
      rows
        .slice(0, limit)
        .map(
          ([p, k, n, d]) =>
            `<div class="row"><div class="body" style="overflow-wrap:anywhere">${esc(p)}<small>${esc(k)} · ${esc(d)} days old</small></div>${size(n)}</div>`,
        )
        .join("") ||
        empty(
          report
            ? "No candidates"
            : db.private
              ? "Load the latest report to begin"
              : "Inspect a folder or open a previous report",
        ),
      rows.length > limit ? btn("more", "Show more") : "",
    )
  );
}
function linePanelForFiles() {
  return panel(
    "Individual conversations",
    line(
      "Back up one file",
      "Choose a chat transcript in JSONL format.",
      btn("save", "Back up file"),
    ) +
      line(
        "Find a saved file",
        "Open the encrypted backup folder to list earlier copies below.",
        btn("vault", "Open backup folder"),
      ),
  );
}
function vault() {
  return (
    heading(
      "Backups",
      db.private
        ? "Request a new copy of your history or restore an archive to a separate folder."
        : "Back up a project folder or recover a separate copy. Keep the password off this computer.",
      db.private
        ? btn("backup", "Request backup", "", "primary") +
            btn("key", "Recovery key")
        : btn("ops-save", "Protect folder", "", "primary") +
            btn("ops-list", "Recover folder"),
    ) +
    panel(
      db.private ? "Project folders" : "Before you start",
      line(
        "Check backup space",
        "Compare the space you need with the space available.",
        btn("ops-capacity", "Check space"),
      ) +
        (db.private
          ? line(
              "Encrypted folder backup",
              "Use Restic to save or restore a project separately from your chat history.",
              btn("ops-save", "Protect folder") +
                btn("ops-list", "Recover folder"),
            )
          : ""),
    ) +
    (db.private ? "" : linePanelForFiles()) +
    panel(
      db.private ? "Remote archives" : "Saved conversation files",
      db.private
        ? db.archives
            .map(
              (r, i) =>
                `<div class="row"><div class="body">${esc(r.title)}<small>${esc(r.date)}</small></div>${btn("recover", "Seagate", i)}${r.drive ? btn("drive", "Drive", i) : ""}</div>`,
            )
            .join("") || empty("No archives listed")
        : snaps
            .map(
              ([t, id]) =>
                `<div class="row"><div class="body">${date(t)}<small>${esc(id.slice(0, 16))}</small></div>${btn("recover", "Restore", id)}</div>`,
            )
            .join("") ||
            empty(
              "No file backups loaded",
              "Choose Open backup folder above to see saved conversations.",
            ),
    )
  );
}
function pageHelp(k) {
  if (db.tour)
    return {
      home: [
        "Explore Shelf with fictional conversations.",
        "Choose Conversations, then open a sample title.",
        "Close the tour to reset the examples.",
      ],
      sessions: [
        "Practice finding a conversation.",
        "Type part of a sample title in the search box. Open a result to see its details.",
        "Only examples appear here.",
      ],
      timeline: [
        "See how a topic developed.",
        "Search for a word from a sample title and compare the dates.",
        "Similar titles are suggestions. No conversations are merged.",
      ],
    }[k];
  return {
    settings: [
      "Choose how Shelf works.",
      "Open Connected apps to manage your conversations or Advanced settings to change the plan.",
      "Open a section to review your choices before making changes.",
    ],
    home: [
      "Decide where to start.",
      db.demo
        ? "Search by topic. Choose the accounts Shelf can read when asked."
        : "Open Conversations to resume work or Storage to investigate disk usage.",
      db.demo
        ? "Try a sample chat opens an isolated tour. Your workspace stays separate."
        : "Opening a section alone does not archive conversations.",
    ],
    discovery: [
      "Choose what Shelf can see.",
      "Scan this computer, select a device, drives and app profiles, then review the folders and schedule. Save the plan.",
      "Saving remembers your choices. Use Connected apps to load conversations. Backups and daily jobs need separate actions.",
    ],
    sessions: [
      "Find a conversation and decide what to do with it.",
      "Search for a few words. Try History for older chats. Open a title to read it or check where it will reopen.",
      db.private
        ? "Change project updates a Shelf label. Actions under Original app affect that app. For practice, go to Connected apps → Open portable library → Conversations → Test safely."
        : "Quiet hides older items in Shelf. Test safely uses examples. Choose apps starts a separate review before you can archive in the original app.",
    ],
    timeline: [
      "Reconstruct a topic across apps.",
      "Type a topic in the search box. Narrow by source or project and change the sort order to start at the beginning.",
      "Matching conversations stay separate. A similar title alone does not prove a connection.",
    ],
    projects: [
      "Group conversations that belong together.",
      "Choose Review matches. Check the proposed project for each title before applying labels.",
      "Project labels change in Shelf only. Undo last batch reverses the latest assignment. Check Git copies compares working folders.",
    ],
    connectors: db.private
      ? [
          "See which apps supply your history.",
          "Check the counts by source. Choose Open portable library to try other sources or practice with examples.",
          "A separate window opens. Your managed history stays here.",
        ]
      : [
          "Bring your selected histories into one search.",
          "Save profiles in Setup first. Tick Include next to each profile you want, then choose Read selected.",
          "Check the resulting list in Conversations. Disconnect returns to Home and keeps the original files.",
        ],
    assessment: [
      "Find out what is using space before cleaning.",
      "Choose Assess sources for your saved plan or Inspect folder for one location. Open Review to see the findings.",
      "A scan reads files and reports what it could check. It does not move or delete them.",
    ],
    activity: [
      "Check whether a scheduled job actually ran.",
      "Open Details for a recent run. Check for skipped locations and failures before relying on the result.",
      "Run now starts an assessment. Daily assessment changes the schedule, not the cleanup rules.",
    ],
    storage: [
      "Find folders and files that grew.",
      db.private
        ? "Choose Refresh readings and compare the largest changes."
        : "Choose Measure folder. Measure the same location again later to see what changed.",
      "The difference shows growth. It does not tell you how much you can safely remove.",
    ],
    care: [
      "Review temporary files before moving them.",
      "Choose Scan temporary files. Eligible means the files match a rule. Protect excludes a group. Quarantine moves eligible files aside.",
      db.expiry
        ? "Automatic expiration is on. Restore files before the seven-day deadline."
        : "Expiration is off. Use Restore to bring files back. Quarantine on the same drive still uses space.",
    ],
    review: [
      "Identify old files that need a human decision.",
      db.private
        ? "Choose Load latest report. Check the path, age and size of each item."
        : "Choose Inspect folder or Open report. Check the path, age and size of each item.",
      "This list is read-only. Check for dependencies and a recoverable backup before removing anything.",
    ],
    vault: [
      "Keep a recoverable copy of your work.",
      db.private
        ? "Choose Request backup. Check the resulting archive and keep the recovery key separately."
        : "Choose Check space, then Protect folder. Select the Restic backup program and a destination. Keep the password separately.",
      "Use Recover folder to restore into an empty location and open the restored files before relying on a backup.",
    ],
  }[k];
}
function showPageHelp() {
  const [why, how, effect] = pageHelp(page);
  popup(
    "<h2>" +
      esc(names[page]) +
      "</h2><p>" +
      esc(why) +
      "</p>" +
      line("How to use it", how) +
      line("What to expect", effect) +
      '<div class="flex">' +
      btn("close", "Got it", "", "primary") +
      "</div>",
  );
}
function draw() {
  document.body.classList.toggle(
    "firstVisit",
    !!(db.demo && !db.tour && page === "home" && !toolsVisible),
  );
  document.body.classList.toggle(
    "firstChats",
    !!(firstResults && db.connected && page === "sessions" && !related),
  );
  document.body.classList.toggle("topicHome", page === "home" && !db.tour);
  q.placeholder = firstResults
    ? "Search for a word you remember"
    : "Search sessions and projects";
  const nav = (k) =>
    btn(
      "nav",
      icon(k) + "<span>" + names[k] + "</span>",
      k,
      page === k ? "selected" : "",
      names[k],
    );
  $("nav").innerHTML = ["home", "sessions", "projects", "care", "settings"]
    .map(nav)
    .join("");
  if (db.tour)
    $("nav").innerHTML =
      "<h4>Guided tour</h4>" +
      ["home", "sessions", "timeline"].map(nav).join("") +
      btn("tour-next", "Next steps") +
      (examplesOpen ? btn("exit-examples", "Exit examples") : "");
  for (const item of $("nav").querySelectorAll("[data-action=nav]")) {
    item.title = pageHelp(item.dataset.v)[0];
    if (item.dataset.v === page) item.setAttribute("aria-current", "page");
  }
  $("shortcuts").innerHTML =
    (!db.demo && groups.length ? "<h4>Quick access</h4>" : "") +
    (db.demo ? [] : groups)
      .slice(0, 4)
      .map(([p], i) =>
        btn(
          "project",
          dot(i) + '<span class="ellipsis">' + label(p) + "</span>",
          p,
          "",
          p,
        ),
      )
      .join("");
  $("foot").innerHTML =
    '<b><i class="dot pulse"></i>' +
    (db.tour
      ? "Examples only"
      : db.demo
        ? "No chats connected"
        : "Local workspace") +
    "</b><small>Session Shelf · Preview 27</small>";
  $("crumb").innerHTML =
    ([
      "vault",
      "assessment",
      "storage",
      "activity",
      "review",
      "discovery",
      "connectors",
    ].includes(page)
      ? btn("nav", "Settings", "settings", "link") + " / "
      : "<span>Workspace &nbsp; / </span>") + names[page];
  if (!$("pageHelp"))
    $("crumb").insertAdjacentHTML(
      "afterend",
      '<button id="pageHelp" class="link" data-action="page-help">How to use</button>',
    );
  $("content").innerHTML =
    goalHint() +
    (db.demo && !db.tour && ["sessions", "timeline"].includes(page)
      ? '<div class="exampleLabel">No conversations connected. Choose accounts to begin.' +
        (page === "sessions"
          ? ""
          : btn("pick-apps", "Choose accounts", "", "link")) +
        "</div>"
      : "") +
    (db.notice ? '<div class="notice">' + esc(db.notice) + "</div>" : "") +
    {
      home,
      settings: preferencesPage,
      assessment: assessmentView,
      activity: activityView,
      discovery: setupView,
      connectors: libraryView,
      sessions,
      timeline: sessions,
      storage,
      projects,
      care: cleanup,
      review,
      vault,
    }[page]();
  const headingNode = $("content").querySelector("h1");
  if (headingNode) headingNode.tabIndex = -1;
  for (const [action, open] of [
    ["more-filters", moreFilters],
    ["sidebars", showSidebars],
    ["tools", toolsVisible],
  ]) {
    $("content")
      .querySelector('[data-action="' + action + '"]')
      ?.setAttribute("aria-expanded", String(open));
  }
}
function popup(html) {
  modal.innerHTML = btn("close", icon("close"), "", "close", "Close") + html;
  const title = modal.querySelector("h2");
  if (title) {
    title.id ||= "dialogTitle";
    modal.setAttribute("aria-labelledby", title.id);
  } else modal.removeAttribute("aria-labelledby");
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function detail(r) {
  const edit = !["archive", "turn"].includes(r.kind);
  const preview =
    db.tour || (db.connected && r.source.startsWith("Claude Desktop · "));
  const canArchive =
    r.archived || (r.time && !r.running && Date.now() / 1000 - r.time > 604800);
  popup(
    `<div class="chatSource">${mark(r.source)}${source(r.source)} · ${date(r.time)}</div>
    <h2>${label(r.title)}</h2><p>${label(r.project)}</p>` +
      (r.reason ? '<p class="wrap">' + esc(r.reason) + "</p>" : "") +
      '<div class="flex">' +
      (preview
        ? "<small>Preview only</small>"
        : btn("read", "Read conversation", r.uid, "primary")) +
      (r.launch
        ? btn(
            "launch",
            db.connected
              ? "Review destination"
              : "Open in " + source(r.destination) + " ↗",
            r.uid,
            preview ? "primary" : "secondary",
          )
        : "") +
      "</div>" +
      '<pre id="text" tabindex="0" aria-label="Conversation text">' +
      (esc(r.last) || "No preview available.") +
      "</pre>" +
      '<details class="chatMore"><summary>More actions</summary>' +
      btn("related", "Related timeline", r.uid) +
      continuityActions(r) +
      (edit
        ? '<section><h3>Organize in Shelf</h3><small>These edits only affect Session Shelf.</small><div class="flex">' +
          btn("assign", "Change project", r.uid) +
          btn("title", "Edit title", r.uid) +
          btn("hidden", r.hidden ? "Unhide" : "Hide", r.uid) +
          "</div></section>"
        : "") +
      (r.native
        ? '<section><h3>Original app</h3><small>These changes appear in the app’s sidebar.</small><div class="flex">' +
          btn("rename", "Rename in app", r.uid) +
          (canArchive
            ? btn(
                "native",
                r.archived ? "Unarchive in app" : "Archive in app",
                r.uid,
              )
            : "") +
          "</div></section>"
        : "") +
      "<details><summary>Conversation ID</summary>" +
      line("ID", r.id, btn("copy", "Copy ID", r.uid)) +
      "</details></details>",
  );
}
function toast(s, wait = false) {
  clearTimeout(timer);
  if (modal.open) {
    $("dialogStatus")?.remove();
    const status = document.createElement("p");
    status.id = "dialogStatus";
    status.className = "notice";
    status.setAttribute("role", "status");
    status.textContent = s;
    modal.append(status);
    status.scrollIntoView({ block: "nearest" });
    if (wait) return;
  }
  $("toast").textContent = s;
  $("toast").hidden = false;
  if (!wait) timer = setTimeout(() => ($("toast").hidden = true), 5000);
}
async function api(action, args = {}) {
  $("dialogStatus")?.remove();
  busy = true;
  q.readOnly = true;
  if ($("topic")) $("topic").readOnly = true;
  let t = setTimeout(
    () =>
      toast(
        action === "load"
          ? "Reading local sources…"
          : action === "full"
            ? "Searching message history…"
            : "Working…",
        true,
      ),
    700,
  );
  try {
    const res = await window.pywebview.api.call(action, {
      version: db?.version,
      ...args,
    });
    if (!res.ok) throw Error(res.error);
    return res.value;
  } finally {
    clearTimeout(t);
    $("dialogStatus")?.remove();
    busy = false;
    q.readOnly = false;
    if ($("topic")) $("topic").readOnly = false;
    $("toast").hidden = true;
  }
}
function reset(k) {
  firstResults = false;
  showSidebars = false;
  moreFilters = false;
  page = k;
  origin = project = q.value = "";
  filter = "Active";
  related = null;
  limit = 45;
  $("scroll").scrollTop = 0;
}
function confirmAction(title, description, a, v) {
  popup(
    "<h2>" +
      title +
      "</h2><p>" +
      description +
      '</p><div class="flex">' +
      btn("close", "Cancel") +
      btn(
        "yes-" + a,
        {
          clean: "Move to quarantine",
          restore: "Restore files",
          protect: care?.protected?.includes(v)
            ? "Remove protection"
            : "Protect group",
          key: "Show key",
          backup: "Request backup",
          recover: "Restore copy",
          drive: "Restore copy",
          root: "Choose folder",
          native: db.rows[Number(v)]?.archived
            ? "Unarchive in app"
            : "Archive in app",
        }[a] || "Confirm",
        v,
        "primary",
      ) +
      "</div>",
  );
}

async function act(a, v) {
  if (busy) return;
  if (a === "space-start") return spaceStart();
  if (a === "space-results") return spaceResults();
  if (a === "space-type") {
    let first = true;
    modal.querySelectorAll(".spaceItem").forEach((el) => {
      el.hidden = v !== "all" && el.dataset.kind !== v;
      el.open = first && !el.hidden;
      if (!el.hidden) first = false;
    });
    return;
  }
  if (a === "space-show") {
    const [row, index] = v.split("-").map(Number);
    return api("space-show", { row, index, ticket: spaceReport.ticket });
  }
  if (a === "space-sample") {
    spaceReport = await api(a);
    return spaceResults();
  }
  if (a === "space-scan") {
    const compare = $("spaceCompare").checked,
      deep = $("spaceDeep").checked;
    popup(
      '<h2>Checking your folder</h2><p role="status">Large folders may take several minutes. Your files stay in place.</p><progress aria-label="Scanning"></progress>',
    );
    const result = await api("space-scan", { compare, deep });
    if (!result) return spaceStart();
    spaceReport = result;
    return spaceResults();
  }
  if (a === "daily-open") {
    if (db.daily.hour != null && !db.daily.other) {
      try {
        if (!(await api("daily-status")))
          return dailyDialog(
            "Windows schedule missing or disabled. Turn off and set up again.",
          );
      } catch {
        return dailyDialog("Could not verify the Windows schedule.");
      }
    }
    return dailyDialog();
  }
  if (a === "daily-save" || a === "daily-off") {
    const chats = !!$("dailyChats")?.checked,
      group = $("dailyGroup")?.value || null;
    const off = a === "daily-off";
    const hour =
      off || $("dailyHour").value === "" ? null : Number($("dailyHour").value);
    if (hour != null && chats && db.daily.temporary)
      return dailyDialog("Save your profiles first or schedule files only.");
    if (!off && !chats && !group)
      return dailyDialog("Select a chat or file routine first.");
    try {
      set(
        await api("daily", {
          mode: off ? "off" : "save",
          chats,
          group,
          hour,
          revision: db.daily.revision,
        }),
      );
    } catch {
      return dailyDialog(
        "Could not verify this change. Refresh Shelf and check the Windows schedule and saved profiles before trying again.",
      );
    }
    try {
      care = await api("checkup");
    } catch {
      care = null;
    }
    draw();
    return dailyDialog(
      off
        ? "Daily care is off."
        : hour != null
          ? "Schedule saved. You can close Shelf."
          : "Settings saved. Check the results below.",
    );
  }
  if (a === "exit-examples") toolsVisible = false;
  if (a === "try-examples" || a === "exit-examples") {
    const result = await api(a);
    examplesOpen = a === "try-examples";
    modal.close();
    chosenGoal = "";
    set(result);
    reset("home");
    draw();
    return;
  }
  if (a === "tools") {
    toolsVisible = !toolsVisible;
    draw();
    return;
  }
  if (a === "recheck") {
    return act("refresh");
  }
  if (a === "check-held" || a === "check-files") {
    if (a === "check-held" && care?.stored != null) {
      const result = await api("inspect-quarantine");
      for (const [key, r] of Object.entries(result.rows)) {
        if (!care.rows[key]) care.rows[key] = r;
        else care.rows[key].held = r.held;
      }
      delete care.stored;
      care.stats.errors += result.errors;
    }
    reset("care");
    draw();
    if (a === "check-files") return act("clean", v);
    const recovery = $("content").querySelector('[data-action="restore"]');
    if (recovery) recovery.scrollIntoView({ block: "center" });
    else toast("No restorable groups found. Review the check for errors.");
    return;
  }
  if (a === "organize-connect" || a === "search-topic") {
    organizeNext = a === "organize-connect";
    return searchTopic();
  }
  if (a === "all-chats") {
    firstResults = false;
    draw();
    return;
  }
  if (a === "switch-app") {
    organizeNext = false;
    const prior = q.value;
    set(await api("connector-close"));
    reset("home");
    q.value = prior;
    draw();
    return pickApps();
  }
  if (a === "go-import") {
    modal.close();
    return act("nav", "connectors");
  }
  if (a === "pick-apps") {
    organizeNext = page === "projects";
    return pickApps();
  }
  if (a === "open-apps") return openApps();
  if (a === "go-setup") {
    modal.close();
    return act("nav", "discovery");
  }
  if (a === "sidebars") {
    showSidebars = !showSidebars;
    chosenGoal = "";
    draw();
    return;
  }
  if (a === "more-filters") {
    moreFilters = !moreFilters;
    draw();
    return;
  }
  if (a === "goal" && !db.tour && Object.hasOwn(goals, v)) {
    const target = goals[v][0];
    await act("nav", target);
    if (page !== target) return;
    chosenGoal = v;
    showSidebars = v === "tidy";
    if (v === "find") filter = "History";
    draw();
    if (v === "find") q.focus();
    return;
  }
  if (a === "dismiss-goal") {
    chosenGoal = "";
    $("goalHint")?.remove();
    return;
  }
  if (a === "nav" || a === "all" || a === "project") chosenGoal = "";
  if (a === "page-help") return showPageHelp();
  let uid = Number(v),
    r = db?.rows[uid],
    value = $("value")?.value,
    approved = a.startsWith("yes-");
  if (approved) a = a.slice(4);
  if (a.startsWith("original-") && !db.tour && !db.private)
    return originalAction(a, v);
  if (a === "sidebar-info") return sidebarInfo();
  if (a === "sidebar-toggle") {
    const next = await api("sidebar-set", { enabled: v === "on" });
    modal.close();
    set(next);
    reset("sessions");
    draw();
    lastSidebarCheck = Date.now();
    return;
  }
  if (a.startsWith("transfer") && !db.tour && r) return transferAction(a, r);
  if (
    db &&
    !db.tour &&
    (a.startsWith("library-") ||
      (a === "nav" && v === "connectors") ||
      (a === "refresh" && page === "connectors") ||
      (a === "launch" && db.connected))
  )
    return libraryAction(a, v, approved);
  if (db?.tour && a === "tour-search") {
    modal.close();
    reset("sessions");
    q.value = "release";
    q.oninput();
    return;
  }
  if (db?.tour && a === "tour-stars") {
    modal.close();
    reset("sessions");
    filter = "Favorites";
    draw();
    return;
  }
  if (db?.tour && a === "tour-next")
    return popup(
      "<h2>Ready for your own workspace?</h2>" +
        note(
          examplesOpen
            ? "Exit examples to return to your own workspace."
            : "Open Session Shelf 27 from Start to connect your own apps.",
        ) +
        line(
          "Discover",
          "Exit examples and choose the app you used. Select the account you want to read.",
        ) +
        line(
          "Read",
          "Choose accounts to see its chats, or use More options to import a file.",
        ) +
        line(
          "Protect",
          "Use a disposable folder to practice backup and recovery. Skip cleanup during this pilot.",
        ) +
        line(
          "Send feedback",
          "Which task was confusing? What did you expect instead? Leave out private paths, messages and passwords.",
        ),
    );
  if (a.startsWith("setup-")) return setupAction(a, v, approved);
  if (a.startsWith("ops-")) return handleOps(a, v, approved);
  if (
    (a === "nav" && ["assessment", "activity"].includes(v)) ||
    (a === "refresh" && ["assessment", "activity"].includes(page))
  )
    return handleOps("ops-page", a === "refresh" ? page : v);

  if (a === "pick") {
    $("value").value = v;
    return;
  }
  if (a === "close") return modal.close();
  if (a === "refresh" && page === "discovery") return showDiscovery("devices");
  if (a === "nav" && v === "discovery") return showDiscovery("devices");
  if (a === "discover" || a === "devices") return showDiscovery(a);
  if (a === "stage") {
    stage = Number(v);
    $("scroll").scrollTop = 0;
    draw();
    return;
  }
  if (a === "helpPeer") return setupAction("setup-add", "", false);
  if (a === "refresh") {
    lastSidebarCheck = Date.now();
    set(await api("load"));
    related = null;
    report = null;
    care = null;
    if (!db.tour) {
      try {
        care = await api("checkup");
      } catch {
        care = null;
      }
    }
  } else if (!db) return;
  else if (a === "organize") {
    reset("sessions");
    filter = "Unassigned";
  } else if (a === "scanHome") {
    const scan = await api("cleanup", { op: "scan", group: null });
    reset("care");
    care = scan;
  } else if (a === "nav" || a === "reset" || a === "all") {
    if (
      a === "nav" &&
      !related &&
      ((page === "sessions" && v === "timeline") ||
        (page === "timeline" && v === "sessions"))
    ) {
      page = v;
      firstResults = showSidebars = false;
      $("scroll").scrollTop = 0;
      draw();
      return;
    }
    const previous = filter;
    reset(a === "all" ? "sessions" : a === "reset" ? page : v);
    if (a === "all") filter = previous;
  } else if (a === "more") limit += 80;
  else if (a === "sort") reverse = !reverse;
  else if (a === "filter") {
    filter = v;
    limit = 45;
  } else if (a === "project") {
    reset(page === "timeline" ? "timeline" : "sessions");
    project = v;
    filter = "History";
  } else if (a === "topic") {
    reset("timeline");
    q.value = v;
  } else if (a === "detail") return detail(r);
  else if (a === "read") {
    const previousText = $("text").textContent;
    $("text").textContent = (
      (await api("read", { uid })) || "No local messages available."
    )
      .replace(/^Você · /gm, "You · ")
      .replace(/^IA · /gm, "Assistant · ");
    if ($("text").textContent === previousText)
      $("text").textContent =
        "Preview only · No additional messages available.\n\n" + previousText;
    return;
  } else if (a === "copy") {
    let el = document.createElement("textarea");
    modal.append(el);
    el.value = r.id;
    el.select();
    if (!document.execCommand("copy")) throw Error("Clipboard");
    el.remove();
    return;
  } else if (a === "related") {
    let matches = await api(a, { uid });
    reset("timeline");
    related = new Map(matches);
  } else if (a === "full" || a === "semantic") {
    const query = q.value;
    let result = await api(a, { query });
    if (query !== q.value) return;
    reset("sessions");
    q.value = query;
    related = new Map(
      (result.matches || result)
        .filter((i) => db.rows[i] && !db.rows[i].hidden && !db.rows[i].auto)
        .map((i) => [
          db.rows[i].primaryUid ?? i,
          a === "full" ? "Text match" : "Similar meaning",
        ]),
    );
    if (db.connected)
      db.notice =
        (db.notice || "").split("Message search ·")[0] +
        "Message search · First 120,000 characters per conversation. " +
        num(result.errors) +
        " cards or records without searchable text, changed or skipped. Linked matches appear under the main conversation. Hidden items and automations are excluded.";
    if (result.errors)
      toast(num(result.errors) + " records could not be read.");
  } else if (["launch", "course", "folder", "companion"].includes(a)) {
    if (!(await api(a, { uid: a === "launch" ? uid : undefined, index: uid })))
      throw Error("Unavailable");
  } else if (["title", "assign", "rename"].includes(a) && !approved) {
    return popup(
      "<h2>" +
        (a === "rename"
          ? "Rename in original app"
          : a === "title"
            ? "Edit local title"
            : "Change project") +
        '</h2><label for="value">' +
        (a === "assign" ? "Project name in Shelf" : "Conversation title") +
        '</label><input class="field" id="value" maxlength="' +
        (a === "rename" ? 120 : 180) +
        '" value="' +
        esc(
          a === "assign"
            ? r.project === "Unassigned"
              ? r.suggestion || ""
              : r.project
            : r.title,
        ) +
        '">' +
        (a === "assign"
          ? '<div class="filters">' +
            groups
              .slice(0, 6)
              .map(([name]) => btn("pick", esc(name), name))
              .join("") +
            "</div>"
          : "") +
        btn("yes-" + a, "Save changes", v, "primary"),
    );
  } else if (["star", "hidden", "title", "assign"].includes(a)) {
    set(
      await api("edit", {
        uid,
        field: a === "assign" ? "project" : a,
        value: ["star", "hidden"].includes(a) ? !r[a] : value.trim(),
      }),
    );
  } else if (a === "native" || a === "rename") {
    if (!approved)
      return confirmAction(
        r.archived ? "Unarchive session?" : "Archive session?",
        "This changes the sidebar in the original app.",
        a,
        v,
      );
    await api("native", { uid, title: a === "rename" ? value.trim() : null });
    set(await api("load"));
    related = null;
  } else if (a === "import")
    return popup(
      '<h2>Connect your sessions</h2><p>Choose one account at a time. Open a folder of Claude Code or Codex transcripts, individual files, or an exported catalog.</p><pre>Claude Code    %USERPROFILE%\\.claude\\projects\nCodex          %USERPROFILE%\\.codex\\sessions</pre><p>Folder scans read up to 5,000 JSONL files. This replaces the current view. Original files stay untouched.</p><div class="flex">' +
        btn("directory", "Choose folder", "", "primary") +
        btn("files", "Select files") +
        btn("catalog", "JSONL catalog") +
        "</div>",
    );
  else if (["directory", "files", "catalog", "root", "new"].includes(a)) {
    if (a === "root" && !approved)
      return confirmAction(
        "Set project folder?",
        "Choose where new projects will live. Shelf will create Work, Personal, Infrastructure, Lab and Archive folders there.",
        a,
        v,
      );
    if (a === "new" && !approved)
      return popup(
        "<h2>New project</h2><p>Use lowercase letters, numbers and hyphens." +
          " A new folder will be created in the category you choose." +
          '</p><label for="value">Project name</label><input class="field" placeholder="project-name" id="value"><div class="flex"><label for="category">Category</label><select id="category"><option>Work</option><option>Personal</option><option>Infrastructure</option><option>Lab</option></select>' +
          btn("yes-new", "Create project", "", "primary") +
          "</div>",
      );
    let result = await (a === "new"
      ? api("project", { name: value, category: $("category").value })
      : a === "root"
        ? api(a)
        : api("import", {
            native: a !== "catalog",
            folder: a === "directory",
          }));
    if (result) {
      set(result);
      if (["directory", "files", "catalog"].includes(a)) reset("sessions");
    }
  } else if (a === "storage" || a === "measure")
    db.disk = (await api(a)) || db.disk;
  else if (a === "review" || a === "report")
    report = (await api("review", { report: a === "report" })) || report;
  else if (["scan", "protect", "restore", "clean"].includes(a)) {
    if (a === "clean" && !approved) {
      const plan = await api("cleanup", { op: a, group: v });
      cleanToken = plan.token;
      if (!plan.files) return toast("No eligible files. Refresh the scan.");
      return confirmAction(
        "Quarantine " + num(plan.files) + " files?",
        cleanName(v) +
          " · " +
          size(plan.bytes) +
          "<br>Only files matching this rule and at least " +
          db.cleanable[v] +
          " days old will move to compressed storage on this drive. Changed files will be skipped. " +
          (db.expiry
            ? "Restore them within seven days before automatic removal."
            : "Automatic removal is off. Use Restore to bring them back.") +
          "<br><br>Showing " +
          plan.paths.length +
          " of " +
          num(plan.files) +
          " paths. This review expires in 10 minutes.<br>" +
          plan.paths.map(esc).join("<br>"),
        a,
        v,
      );
    }
    if (!approved && a !== "scan")
      return confirmAction(
        {
          protect: care.protected.includes(v)
            ? "Remove protection?"
            : "Protect group?",
          restore: "Restore group?",
          clean: "Move eligible files to quarantine?",
        }[a],
        cleanName(v) +
          (a === "restore"
            ? "<br>Return available files to their original locations and protect this group from future cleanup. Existing files will not be overwritten."
            : protectedGroupText(v)),
        a,
        v,
      );
    care = await api("cleanup", {
      op: a,
      group: v || null,
      token: a === "clean" ? cleanToken : undefined,
    });
    if (a === "restore") {
      draw();
      return popup(
        "<h2>Restore results</h2>" +
          note(
            size(care.stats.restored || 0) +
              " restored · " +
              num(care.stats.conflicts || 0) +
              " conflicts · " +
              num(care.stats.errors || 0) +
              " errors",
          ) +
          btn("close", "Done"),
      );
    }
    if (a === "clean") {
      cleanToken = null;
      draw();
      return popup(
        "<h2>Quarantine results</h2>" +
          note(
            (care.stats.count || 0) +
              " files moved to quarantine · " +
              (care.stats.skipped || 0) +
              " skipped · " +
              (care.stats.errors || 0) +
              " errors. Observed change in free space " +
              size(care.delta) +
              ". Other programs can affect this reading.",
          ),
      );
    }
  } else if (a === "vault" || a === "save") {
    if (!approved)
      return popup(
        "<h2>Conversation backups</h2><p>Choose your trusted copy of restic.exe, then the folder that holds your encrypted backups." +
          (a === "save"
            ? " Select a JSONL session file to save. Keep your password separately."
            : "") +
          '</p><label for="value">Backup password</label><input type="password" id="value" class="field" autocomplete="off">' +
          (a === "save"
            ? '<label for="repeat">Confirm password</label><input class="field" type="password" id="repeat" autocomplete="off">'
            : "") +
          btn("yes-" + a, "Continue", "", "primary"),
      );
    if (!value || (a === "save" && value !== $("repeat").value)) {
      $("error")?.remove();
      const field = $(value ? "repeat" : "value");
      field.insertAdjacentHTML(
        "beforebegin",
        '<p class="notice" id="error" role="alert">' +
          (value
            ? "The passwords don’t match."
            : "Enter the backup password.") +
          "</p>",
      );
      field.focus();
      return;
    }
    modal.close();
    snaps = (await api("vault", { password: value, save: a === "save" })) || [];
  } else if (["drive", "recover", "key", "backup"].includes(a)) {
    if (!approved)
      return confirmAction(
        { backup: "Request a backup?", key: "Show your private recovery key?" }[
          a
        ] || "Restore to a separate folder?",
        a === "key"
          ? "Only continue in private."
          : "Your original sessions will be preserved.",
        a,
        v,
      );
    const result = await api(a === "drive" ? "recover" : a, {
      drive: a === "drive",
      index: uid,
      snapshot: v,
    });
    if (result && a !== "key") {
      modal.close();
      toast(
        a === "backup"
          ? "Backup requested. Completion has not been verified."
          : "Restored to " + result,
      );
    }
  }
  modal.close();
  draw();
}
function fail(e) {
  const msg =
    "Could not complete this action (" +
    esc(e.message) +
    "). Check your selection and access, then retry.";
  if (modal.open) {
    $("error")?.remove();
    modal.insertAdjacentHTML(
      "beforeend",
      '<p class="notice" role="alert" id="error">' + msg + "</p>",
    );
    $("error").scrollIntoView({ block: "nearest" });
  } else if (!db)
    $("content").innerHTML =
      empty("Workspace unavailable", msg) + btn("refresh", "Retry");
  else toast(msg);
}
modal.addEventListener("change", (e) => {
  if (e.target.id === "spaceDeep") {
    $("spaceCompare").disabled = e.target.checked;
    if (e.target.checked) $("spaceCompare").checked = false;
  }
  if (e.target.id === "dailyHour") {
    const button = modal.querySelector('[data-action="daily-save"]');
    if (button)
      button.textContent =
        e.target.value === "" ? "Save and run now" : "Save schedule";
  }
});
modal.onclose = () => {
  if (!modal.open) modal.replaceChildren();
};
document.addEventListener("click", (e) => {
  let b = e.target.closest("[data-action]");
  if (!b) return;
  const previousPage = page;
  const keyboard = e.detail === 0;
  act(b.dataset.action, b.dataset.v)
    .then(() => {
      if (!keyboard || modal.open || document.activeElement !== document.body)
        return;
      if (previousPage !== page)
        $("content").querySelector("h1")?.focus({ preventScroll: true });
      else if (["more-filters", "sidebars", "tools"].includes(b.dataset.action))
        $("content")
          .querySelector('[data-action="' + b.dataset.action + '"]')
          ?.focus();
    })
    .catch(fail);
});
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key.toLowerCase() === "k" && !modal.open) {
    e.preventDefault();
    if ($("topic")) {
      $("topic").focus();
      $("topic").select();
      return;
    }
    q.focus();
    q.select();
  }
  if (e.key !== "Enter" || e.isComposing || modal.open) return;
  if (e.target === $("topic")) {
    e.preventDefault();
    if (!e.repeat) act("search-topic").catch(fail);
  } else if (e.target === q) {
    e.preventDefault();
    if (!e.repeat && !busy)
      document.querySelector("#content .row button.body")?.click();
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "topic") q.value = e.target.value;
});
q.oninput = () => {
  if (!db || busy) return;
  if (!["timeline", "sessions"].includes(page)) {
    page = "sessions";
    origin = project = "";
  }
  related = null;
  if (
    ![
      "Notes",
      "Automations",
      "Copies",
      "Hidden",
      "Archived",
      "Unassigned",
      "Backups",
    ].includes(filter)
  )
    filter = q.value || firstResults ? "History" : "Active";
  limit = 45;
  $("scroll").scrollTop = 0;
  draw();
};
document.addEventListener("change", (e) => {
  if (e.target.id === "origin") origin = e.target.value;
  else if (e.target.id === "project") project = e.target.value;
  else return;
  limit = 45;
  draw();
});
$("glass").innerHTML = icon("search");
$("refresh").innerHTML = icon("refresh");
window.addEventListener("pywebviewready", () => act("refresh").catch(fail));

let devices,
  selection,
  stage = 0;
function scopeItem(r, k, x, main, detail) {
  const id = r.device.id,
    checked =
      k === "device" ? !!selection[id] : selection[id][k].includes(x.id);
  const blocked = x.status === "unavailable";
  return `<label class="row choose"><input type="checkbox" data-device="${esc(id)}" data-bucket="${k}" value="${esc(x.id)}" ${checked ? "checked" : ""} ${blocked ? "disabled" : ""}><span class="body"><strong>${main}</strong><small>${detail}</small></span><span class="tag ${blocked ? "" : "live"}">${esc(x.status)}</span></label>`;
}
document.addEventListener("change", (e) => {
  const box = e.target,
    k = box.dataset.bucket,
    id = box.dataset.device;
  if (!k || page !== "discovery") return;
  if (k === "device") {
    if (box.checked)
      selection[id] = {
        captured: devices.reports.find((r) => r.device.id === id).captured,
        volumes: [],
        sources: [],
      };
    else delete selection[id];
  } else {
    const ids = new Set(selection[id][k]);
    if (box.checked) ids.add(box.value);
    else ids.delete(box.value);
    selection[id][k] = [...ids];
  }
  draw();
});
