let profileList, resumeTicket;
function libraryView() {
  const title = heading(
    "Connected apps",
    db.private ? "See where your conversations come from and which ones you can reopen." : db.demo ? "Choose an app for this visit or use Setup to save your choices." : "Read accounts from your saved plan or import a conversation file.",
    btn("nav", "Setup", "discovery"),
  );
  if (db.private)
    return (
      title +
      panel(
        "Managed library",
        group(db.rows, "source")
          .map(([name, count]) =>
            line(
              name,
              count +
                " records · " +
                db.rows.filter((r) => r.source === name && r.launch).length +
                " can reopen in the original app",
            ),
          )
          .join(""),
        btn("library-window", "Open portable library ↗", "", "primary"),
      ) +
      note(
        "Portable imports open in a separate window. They cannot replace your managed library.",
      )
    );
  const rows = profileList.profiles
    .map((p) =>
      line(
        p.tool + " · " + p.profile,
        p.capability + " · " + p.path,
        p.enabled
          ? '<label class="flex"><input type="checkbox" data-profile="' +
              esc(p.id) +
              '"> Include</label>'
          : "",
      ),
    )
    .join("");
  return (
    title +
    (db.demo ? panel("Just for this visit", line("Find a chat", "Choose an account without changing your saved plan.", btn("pick-apps", "Choose an app", "", "primary"))) : "") +
    (db.demo
      ? ""
      : panel(
          "Current view",
          line(
            db.connected ? "Connected sources" : "Local import",
            db.rows.length +
              " records · Disconnect to close this library. Saved labels stay on this computer.",
            btn("library-close", "Disconnect"),
          ),
        )) +
    panel(
      "Saved accounts on this computer",
      (!profileList.allowed
        ? note(
            "In Setup, select local profiles, choose Review local transcripts later and save the plan.",
          )
        : !profileList.profiles.some((p) => p.enabled)
          ? note(
              "No accounts are enabled in your plan. Select one in Setup and save the plan.",
            )
          : "") +
        rows +
        (profileList.profiles.some((p) => p.enabled)
          ? '<div class="filters"><label>Newest files per folder <select id="fileCount">' +
            [50, 250, 1000, 5000]
              .map((n) => "<option>" + n + "</option>")
              .join("") +
            "</select></label>" +
            btn("library-open", "Read selected", "", db.demo ? "secondary" : "primary") +
            "</div>" +
            note(
              "T3 includes all local threads. Search covers titles, projects, IDs and excerpts. Refresh to check connected profiles again. Reading replaces this view and leaves original files in place.",
            )
          : ""),
    ) +
    panel(
      "Open a file",
      line(
        "ChatGPT",
        "Choose conversations.json from an extracted export. Read the current branch without signing in.",
        btn("library-export", "Choose export"),
      ) +
        line(
          "Other transcripts",
          "Open a JSONL file or a compatible catalog. File imports have no launch actions.",
          btn("import", "Open files"),
        ),
    ) +
    note(
      "To resume, review the app, profile and destination on a session card. A terminal may use the account currently signed into that profile. Verify it before continuing.",
    )
  );
}
async function libraryAction(a, v, approved) {
  if (a === "nav" || a === "refresh") {
    if (!db.private) profileList = await api("connector-list");
    reset("connectors");
    draw();
    return;
  }
  if (a === "library-window") return api("portable-window");
  if (a === "launch") {
    resumeTicket = null;
    try {
      const plan = await api("connector-preview", { uid: Number(v) });
      resumeTicket = plan.token;
      popup(
        "<h2>Resume in " +
          esc(plan.client) +
          "?</h2>" +
          line("Profile", plan.profile) +
          line("Session ID", plan.ident) +
          line("Location", plan.folder) +
          line("Application", plan.executable) +
          note(
            "Check the signed-in account. The original app may update this session or contact its provider.",
          ) +
          '<div class="flex">' +
          btn("close", "Cancel") +
          btn("library-launch", "Open session", v, "primary") +
          "</div>",
      );
    } catch {
      popup(
        "<h2>Resume blocked</h2>" +
          note(
            "The original app, session, profile or folder could not be verified. Reconnect to reload changes. No other app was opened.",
          ),
      );
    }
    return;
  }
  if (a === "library-launch") {
    const token = resumeTicket;
    resumeTicket = null;
    modal.close();
    try {
      await api("launch", { uid: Number(v), token });
      toast("Open request sent to the original app.");
    } catch {
      toast("Request blocked or expired. Review the destination again.");
    }
    return;
  }
  let args = {};
  if (a === "library-open") {
    args.ids = Array.from(
      document.querySelectorAll("[data-profile]:checked"),
      (e) => e.dataset.profile,
    );
    if (!args.ids.length) return toast("Select at least one profile.");
    args.limit = Number($("fileCount").value);
    if (!approved)
      return confirmAction(
        "Read selected profiles?",
        "Local session text and metadata will replace this view. No conversations will be uploaded.",
        a,
        "",
      );
  }
  if (!["library-open", "library-close", "library-export"].includes(a)) return;
  modal.close();
  let result;
  try {
    result = await api(a.replace("library-", "connector-"), args);
  } catch {
    return popup(
      "<h2>Cannot read this source</h2>" +
        note(
          "Check the file format and access. For changed profiles, refresh Setup, save and try again.",
        ),
    );
  }
  if (!result) return;
  if (result.empty)
    return popup(
      "<h2>No readable sessions</h2>" +
        note(result.notice || "Check your selection and try another profile."),
    );
  set(result);
  reset(db.demo ? "home" : "sessions");
  if (!active.length) filter = "History";
  draw();
}
