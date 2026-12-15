// The recent view is recomputed. Provider records are never modified here.
let lastSidebarCheck = Date.now();
function sidebarPanel() {
  const state = db.sidebar;
  if (!state || db.tour) return "";
  if (state.managed) {
    const m = state.managed;
    return panel(
      "Daily sidebar care",
      line(
        "Claude Desktop & Codex",
        m.at
          ? "Last completed pass · " +
              new Date(m.at * 1000).toLocaleString() +
              " · " +
              m.claude +
              " Claude and " +
              m.codex +
              " Codex archived"
          : "No verified completion yet",
        btn("sidebar-info", "Details"),
      ) +
        (m.waiting
          ? note("Claude was open during that pass. Its cards were left alone.")
          : "") +
        (m.errors || m.unresolved
          ? note(
              "Some metadata or changes need review. Unconfirmed actions are held for inspection.",
            )
          : ""),
    );
  }
  if (!state.available)
    return line(
      "In Shelf only",
      "Select a local T3 or Claude Desktop profile to preview the recent view.",
      btn("nav", "Connected apps", "connectors"),
    );
  return panel(
    "In Shelf only",
    line(
      state.enabled ? "On · older chats move to Quiet" : "Off · keep all chats visible",
      state.eligible.length +
        " conversations " +
        (state.enabled ? "in Quiet" : "eligible") +
        " · more than " +
        state.days +
        " days inactive",
      btn(
        "sidebar-info",
        state.enabled ? "Manage" : "Review rule",
        "",
        "primary",
      ),
    ),
  );
}
function sidebarInfo() {
  const s = db.sidebar;
  if (s.managed) {
    const m = s.managed;
    return popup(
      "<h2>Daily sidebar care</h2>" +
        note(
          "The local Windows task checks Claude Desktop and Codex. T3 has its own schedule. Native changes require more than seven full days of inactivity.",
        ) +
        line(
          "Last completed pass",
          m.at ? new Date(m.at * 1000).toLocaleString() : "Unavailable",
        ) +
        line("Unconfirmed actions", String(m.unresolved ?? "Unknown")) +
        note(
          "Use Archived to find a conversation. Eligible cards offer Unarchive in app. This screen reads the log and does not run a job.",
        ) +
        btn("close", "Close"),
    );
  }
  const sample = s.eligible
    .slice(0, 20)
    .map((i) =>
      line(
        db.rows[i].title,
        db.rows[i].source +
          " · " +
          new Date(db.rows[i].last_activity).toLocaleString(),
      ),
    )
    .join("");
  popup(
    "<h2>Keep Active focused</h2>" +
      note(
        "Shelf moves eligible T3 and Claude Desktop cards to Quiet after more than " +
          s.days +
          " full days. Original apps stay unchanged. Star a card to keep it visible. New activity brings it back on refresh.",
      ) +
      line(
        "Scope",
        "This combination of profiles only. Enabling replaces the previous selection. Shelf checks on connection, on refresh and daily while the Sessions view is open.",
      ) +
      '<div class="flex">' +
      btn("close", "Cancel") +
      btn(
        "sidebar-toggle",
        s.enabled ? "Turn off and show cards" : "Enable recent view",
        s.enabled ? "off" : "on",
        "primary",
      ) +
      "</div>" +
      "<h3>" +
      s.eligible.length +
      " eligible · up to 20 shown</h3>" +
      sample,
  );
}
setInterval(() => {
  if (
    typeof db === "undefined" ||
    !db?.sidebar?.enabled ||
    !db.connected ||
    page !== "sessions" ||
    document.hidden ||
    busy ||
    modal.open ||
    related ||
    q.value ||
    Date.now() - lastSidebarCheck < 86400000
  )
    return;
  lastSidebarCheck = Date.now();
  act("refresh").catch(fail);
}, 60000);
