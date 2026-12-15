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
  projects: "Projects",
  connectors: "Connectors",
  assessment: "Assessment",
  activity: "Activity",
  storage: "Storage",
  care: "Cleanup",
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
    heading(
      "What would you like to do?",
      db.demo
        ? "You’re viewing sample chats. Storage and backup tools use real files."
        : "Choose a task to see where to start. Nothing changes until you take action.",
      db.private
        ? btn("nav", "My sources", "connectors")
        : btn(
            "nav",
            db.needsSetup ? "Set up my apps" : "Connect sources",
            db.needsSetup ? "discovery" : "connectors",
            "primary",
          ) + btn("import", "Import file"),
    ) +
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
      "Choose Organize sessions to review suggested matches. Check the evidence before applying labels. Your project folders stay in place.",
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
function welcome() {
  return (
    '<section class="welcome">' +
    document
      .querySelector(".brand svg")
      .outerHTML.replaceAll("shelfTile", "welcomeTile") +
    "<h1>Find a chat you remember</h1><p>Pick the app you used. Then search for a word from your conversation.</p>" +
    '<div class="flex">' +
    btn("pick-apps", "Choose an app →", "", "primary") +
    "</div>" +
    "<small>Only the accounts you choose will be read. Everything stays on this computer.</small>" +
    '<div class="flex">' +
    btn("try-examples", "Try a sample chat", "", "link") +
    btn("tools", "More options", "", "link") +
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
    line(title, info, btn("nav", "Open", key, "secondary", "Open " + title));
  return (
    heading("Settings", "Manage your apps and choose when Shelf should run.") +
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
    '<h2>Where did you have the conversation?</h2><p>Choose one app to start. You can also combine accounts.</p><div class="choices">' +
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
      btn("open-apps", "Show my chats", "", "primary") +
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
  set(result);
  reset("sessions");
  firstResults = true;
  filter = "History";
  draw();
  q.focus();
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
    goalChooser() +
    '<div class="cards">' +
    cards +
    '</div><div class="columns">' +
    panel(
      "Recent sessions",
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
            q.value ? "Best recent matches" : "Recent chats",
            rows
              .slice(0, 5)
              .map((r) => row(r))
              .join(""),
          )
        : "") +
      '<div class="flex">' +
      btn("all-chats", "Browse all chats", "", "primary") +
      btn("switch-app", "Choose another app") +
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
        ? "Follow a topic across tools. Similarity is a suggestion, not a confirmed link."
        : db.private
          ? "Search titles, projects, session IDs and recent messages."
          : "Open a conversation to read it or assign a project.",
      time
        ? btn("sort", reverse ? "Oldest first ↑" : "Newest first ↓")
        : db.private
          ? btn("companion", "Open remote dashboard ↗")
          : db.tour
            ? btn("nav", "Return to tour", "home")
            : db.demo
              ? btn("pick-apps", "Choose an app", "", "primary")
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
            time ? "Sessions" : "Timeline",
            time ? "sessions" : "timeline",
            "link",
          ),
    )
  );
}
function projects() {
  return (
    heading(
      "Projects",
      "Open a project to see its sessions, including archived conversations.",
      (!db.private ? btn("root", "Set project folder") : "") +
        btn("new", icon("add") + " New project", "", "primary"),
    ) +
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
          "No folder selected",
          "Set a project folder to organize new work.",
        ),
    ) +
    panel(
      "By session",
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
    "<p>Folder and file sizes are logical sizes. Unmonitored changes also affect free space. " +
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
function cleanup() {
  const rows = Object.entries(care?.rows || {}).sort(
    (a, b) => b[1].ready - a[1].ready || b[1].total - a[1].total,
  );
  return (
    heading(
      "Cleanup",
      db.expiry
        ? "Daily cleanup may discard quarantined files after seven days."
        : "Quarantined files stay available for recovery. Automatic expiration is off.",
      btn("scan", "Scan now", "", "primary"),
    ) +
    panel(
      care?.time
        ? size(rows.reduce((n, [, x]) => n + x.ready, 0)) +
            " eligible · " +
            date(care.time)
        : "Cleanup groups",
      rows
        .map(
          ([s, r]) =>
            `<div class="row"><div class="body">${cleanName(s)}<small>${size(r.total)} total · ${size(r.ready)} eligible · ${size(r.held || 0)} quarantined · ${r.errors || 0} errors</small></div>${db.rules.includes(s) ? btn("protect", care.protected.includes(s) ? "Unprotect" : "Protect", s) + (r.ready ? btn("clean", "Quarantine", s) : "") + (r.held ? btn("restore", "Restore", s) : "") : '<span class="tag">Measure only</span>'}</div>`,
        )
        .join("") ||
        empty(
          "No readings yet",
          "Scan to check eligible groups. A scan does not move files.",
        ),
    )
  );
}
function review() {
  let rows = report?.review || [];
  return (
    heading(
      "File review",
      "Read-only candidates. Age alone cannot tell you whether a file is safe to delete.",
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
        .join("") || empty(report ? "No candidates" : "Load a report to begin"),
      rows.length > limit ? btn("more", "Show more") : "",
    )
  );
}
function vault() {
  return (
    heading(
      "Backups",
      db.private
        ? "Restore an archive into a separate local folder."
        : "Use a trusted Restic executable and an encrypted repository.",
      db.private
        ? btn("key", "Recovery key") +
            btn("backup", "Request backup", "", "primary")
        : btn("vault", "Open repository") +
            btn("save", "Back up file", "", "primary"),
    ) +
    panel(
      db.private ? "Remote archives" : "Snapshots",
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
              "No repository open",
              "Select a repository to see available snapshots.",
            ),
    )
  );
}
function pageHelp(k) {
  if (db.tour)
    return {
      home: [
        "Explore Shelf with fictional conversations.",
        "Choose Sessions, then open a sample title.",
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
      "Opening this page changes nothing.",
    ],
    home: [
      "Decide where to start.",
      db.demo
        ? "Select Choose an app, check the account you used and select Show my chats."
        : "Open Sessions to resume work or Storage to investigate disk usage.",
      db.demo
        ? "Try a sample chat opens an isolated tour. Your workspace stays separate."
        : "Opening a section alone does not archive conversations.",
    ],
    discovery: [
      "Choose what Shelf can see.",
      "Scan this computer, select a device, drives and app profiles, then review the folders and schedule. Save the plan.",
      "Saving remembers your choices. Use Connectors to load conversations. Backups and daily jobs need separate actions.",
    ],
    sessions: [
      "Find a conversation and decide what to do with it.",
      "Search for a few words. Try History for older chats. Open a title to read it or check where it will reopen.",
      db.private
        ? "Change project updates a Shelf label. Actions under Original app affect that app. For practice, go to Connectors → Open portable library → Sessions → Test safely."
        : "Quiet hides older items in Shelf. Test safely uses examples. Choose apps starts a separate review before you can archive in the original app.",
    ],
    timeline: [
      "Reconstruct a topic across apps.",
      "Type a topic in the search box. Narrow by source or project and change the sort order to start at the beginning.",
      "Matching conversations stay separate. A similar title alone does not prove a connection.",
    ],
    projects: [
      "Group conversations that belong together.",
      "Choose Organize sessions. Review the proposed project for each title before applying labels.",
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
          "Check the resulting list in Sessions. Disconnect returns to Home and keeps the original files.",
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
      "Choose Scan now. Eligible means the files match a rule. Protect excludes a group. Quarantine moves eligible files aside.",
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
        : "Check backup space, then choose Protect folder. Select the Restic backup program and a destination. Keep the password separately.",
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
  for (const item of $("nav").querySelectorAll("[data-action=nav]"))
    item.title = pageHelp(item.dataset.v)[0];
  $("shortcuts").innerHTML =
    (groups.length ? "<h4>Quick access</h4>" : "") +
    groups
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
    (db.tour ? "Examples only" : "Local workspace") +
    "</b><small>Session Shelf · Preview 22</small>";
  $("crumb").innerHTML =
    "<span>" +
    (!["care", "review", "storage", "vault", "activity", "assessment"].includes(
      page,
    )
      ? "Workspace"
      : "Maintenance") +
    " &nbsp; / </span>" +
    names[page];
  if (!$("pageHelp"))
    $("crumb").insertAdjacentHTML(
      "afterend",
      '<button id="pageHelp" class="link" data-action="page-help">How to use</button>',
    );
  $("content").innerHTML =
    goalHint() +
    (db.notice ? '<div class="notice">' + esc(db.notice) + "</div>" : "") +
    (page === "vault"
      ? '<div class="filters">' +
        btn("ops-capacity", "Check backup space") +
        btn("ops-save", "Protect folder", "", "primary") +
        btn("ops-list", "Recover folder") +
        "</div>"
      : page === "projects"
        ? '<div class="filters">' +
          btn("ops-review", "Organize sessions") +
          btn("ops-repos", "Check Git copies") +
          "</div>"
        : "") +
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
}
function popup(html) {
  modal.innerHTML = btn("close", icon("close"), "", "close", "Close") + html;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function detail(r) {
  const edit = !["archive", "turn"].includes(r.kind);
  popup(
    `<div class="flex">${mark(r.source)}${source(r.source)} · ${date(r.time)}</div><h2>${label(r.title)}</h2><p>${label(r.project)} · ${esc(r.id)}</p><p class="wrap">${esc(r.reason || "")}</p><div class="flex">${r.launch ? btn("launch", db.connected ? "Review destination" : "Open in " + source(r.destination) + " ↗", r.uid, "primary") : ""}${db.tour || (db.connected && r.source.startsWith("Claude Desktop · ")) ? "<small>Preview only</small>" : btn("read", "Read session", r.uid)}${btn("related", "Related timeline", r.uid)}${btn("copy", "Copy ID", r.uid)}</div>${continuityActions(r)}<pre id="text">${esc(r.last) || "No preview available."}</pre>${edit ? '<div class="flex">' + btn("title", "Edit title", r.uid) + btn("assign", "Change project", r.uid) + btn("hidden", r.hidden ? "Unhide" : "Hide", r.uid) + "</div><small>These edits only affect Session Shelf.</small>" : ""}${r.native ? '<section><h3>Original app</h3><div class="flex">' + btn("rename", "Rename in app", r.uid) + (r.archived || (r.time && !r.running && Date.now() / 1000 - r.time > 604800) ? btn("native", r.archived ? "Unarchive in app" : "Archive in app", r.uid) : "") + "</div></section>" : ""}`,
  );
}
function toast(s, wait = false) {
  clearTimeout(timer);
  $("toast").textContent = s;
  $("toast").hidden = false;
  if (!wait) timer = setTimeout(() => ($("toast").hidden = true), 5000);
}
async function api(action, args = {}) {
  busy = true;
  q.readOnly = true;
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
    busy = false;
    q.readOnly = false;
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
      btn("yes-" + a, "Confirm", v, "primary") +
      "</div>",
  );
}

async function act(a, v) {
  if (busy) return;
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
    toolsVisible = true;
    draw();
    return;
  }
  if (a === "all-chats") {
    q.value = "";
    firstResults = false;
    draw();
    return;
  }
  if (a === "switch-app") {
    set(await api("connector-close"));
    reset("home");
    draw();
    return pickApps();
  }
  if (a === "go-import") {
    modal.close();
    return act("nav", "connectors");
  }
  if (a === "pick-apps") return pickApps();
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
            : "Open Session Shelf 22 from Start to connect your own apps.",
        ) +
        line(
          "Discover",
          "Scan this computer to list tools and drives. Save only the profiles you intend to inspect.",
        ) +
        line(
          "Read",
          "Open Connectors and select supported local profiles. You can also import a copy of a JSONL transcript.",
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
    if (page === "care") care = await api("care");
  } else if (!db) return;
  else if (a === "organize") {
    reset("sessions");
    filter = "Unassigned";
  } else if (a === "scanHome") {
    const scan = await api("cleanup", { op: "scan", group: null });
    reset("care");
    care = scan;
  } else if (a === "nav" || a === "reset" || a === "all") {
    const previous = filter;
    reset(a === "all" ? "sessions" : a === "reset" ? page : v);
    if (a === "all") filter = previous;
    if (page === "care") care = await api("care");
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
        '</h2><input class="field" id="value" maxlength="' +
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
        "Choose a trusted folder. Work, Personal, Infrastructure, Lab and Archive subfolders will be created.",
        a,
        v,
      );
    if (a === "new" && !approved)
      return popup(
        "<h2>New project</h2><p>Use lowercase letters, numbers and hyphens." +
          (db.private ? "" : " Set your project folder first.") +
          '</p><input class="field" placeholder="project-name" id="value"><div class="flex"><select id="category"><option>Work</option><option>Personal</option><option>Infrastructure</option><option>Lab</option></select>' +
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
        esc(cleanName(v)) +
          " · " +
          size(plan.bytes) +
          " · sample paths below. Local content hashes are checked again before moving files. Changed files will be skipped.<br>" +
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
        cleanName(v),
        a,
        v,
      );
    care = await api("cleanup", {
      op: a,
      group: v || null,
      token: a === "clean" ? cleanToken : undefined,
    });
    if (a === "clean") {
      cleanToken = null;
      draw();
      return popup(
        "<h2>Quarantine results</h2>" +
          note(
            care.stats.count +
              " held · " +
              care.stats.skipped +
              " skipped · " +
              care.stats.errors +
              " errors. Observed change in free space " +
              size(care.delta) +
              ". Other programs can affect this reading.",
          ),
      );
    }
  } else if (a === "vault" || a === "save") {
    if (!approved)
      return popup(
        "<h2>Encrypted repository</h2><p>Select your trusted Restic executable, then the repository folder." +
          (a === "save"
            ? " Select a JSONL session file to save. Keep your password separately."
            : "") +
          '</p><input type="password" id="value" class="field" placeholder="Password">' +
          (a === "save"
            ? '<input class="field" type="password" id="repeat" placeholder="Repeat password">'
            : "") +
          btn("yes-" + a, "Continue", "", "primary"),
      );
    if (!value || (a === "save" && value !== $("repeat").value))
      throw Error("Password mismatch");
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
    if (result && a !== "key")
      toast(
        a === "backup"
          ? "Backup requested. Completion has not been verified."
          : "Restored to " + result,
      );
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
      '<p class="notice" id="error">' + msg + "</p>",
    );
  } else if (!db)
    $("content").innerHTML =
      empty("Workspace unavailable", msg) + btn("refresh", "Retry");
  else toast(msg);
}
modal.onclose = () => {
  if (!modal.open) modal.replaceChildren();
};
document.addEventListener("click", (e) => {
  let b = e.target.closest("[data-action]");
  if (b) act(b.dataset.action, b.dataset.v).catch(fail);
});
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key.toLowerCase() === "k" && !modal.open) {
    e.preventDefault();
    if (document.body.classList.contains("firstVisit"))
      return act("pick-apps").catch(fail);
    q.focus();
    q.select();
  }
  if (e.key === "Enter" && e.target === q)
    document.querySelector("#content .row button.body")?.click();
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
