// The pilot never sends results or reads the session list.
const pilotActions = new Set([
  "original-pilot",
  "original-practice",
  "original-codex-test",
  "original-report",
  "original-copy",
  "original-reset",
]);
const pilotChecks = [
  "Only inactive conversations appeared in the review",
  "Only the selected conversation moved after reopening the app",
  "Recent and pinned conversations stayed visible",
  "Undo restored the conversation after reopening the app",
  "The restored conversation still has its messages",
];
const pilotApps = ["Not tested", "Codex", "Claude Desktop Code"];
const pilotAnswers = ["Not checked", "Yes", "No", "Blocked"];
let rehearsal = null,
  cliResult = null,
  pilotApp = 0,
  observations = pilotChecks.map(() => 0);

function pilotSummary() {
  const actual =
    pilotApp === 0
      ? "Not tested"
      : observations.includes(2)
        ? "Mismatch"
        : observations.includes(3)
          ? "Blocked"
          : observations.includes(0)
            ? "Incomplete"
            : "Reported complete";
  return [
    "Session Shelf • Preview 25 • Windows pilot",
    "Synthetic Claude card check — " + (rehearsal?.status || "not run"),
    "Synthetic Codex command check — " + (cliResult || "not run"),
    "Original app (tester report) — " + pilotApps[pilotApp],
    "Outcome — " + actual,
    ...(pilotApp
      ? pilotChecks.map(
          (text, i) => text + " — " + pilotAnswers[observations[i]],
        )
      : []),
  ].join("\n");
}
function pilotSelect(id, label, choices, current) {
  return (
    '<label class="row"><span class="body wrap">' +
    esc(label) +
    '</span><select id="' +
    id +
    '">' +
    choices
      .map(
        (t, i) =>
          "<option " +
          (current === i ? "selected" : "") +
          ">" +
          esc(t) +
          "</option>",
      )
      .join("") +
    "</select></label>"
  );
}
async function pilotReview(action) {
  if (action === "original-reset") {
    observations = pilotChecks.map(() => 0);
    pilotApp = 0;
    rehearsal = null;
    cliResult = null;
  }
  if (action === "original-copy") {
    const box = $("pilotText");
    box.value = pilotSummary();
    box.focus();
    box.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch {}
    $("pilotStatus").textContent = copied
      ? "Copied. Nothing was sent."
      : "Press Ctrl+C to copy the selected text.";
    return;
  }
  if (action === "original-report") {
    popup(
      "<h2>Record a test result</h2>" +
        note(
          "Report one disposable profile at a time. Use Not checked for anything you did not see. Switching apps clears the answers. Nothing is uploaded.",
        ) +
        pilotSelect("pilotApp", "Original app", pilotApps, pilotApp) +
        pilotChecks
          .map((t, i) =>
            pilotSelect("pilotCheck" + i, t, pilotAnswers, observations[i]),
          )
          .join("") +
        '<h3>Anonymous summary</h3><textarea id="pilotText" aria-label="Report preview" readonly rows="9" style="width:100%"></textarea><p id="pilotStatus" role="status"></p><div class="flex">' +
        btn("close", "Close") +
        btn("original-reset", "Reset test") +
        btn("original-copy", "Copy summary", "", "primary") +
        "</div>",
    );
    const update = () => {
      pilotChecks.forEach((_, i) => {
        const field = $("pilotCheck" + i);
        field.disabled = !pilotApp;
        field.selectedIndex = observations[i];
      });
      $("pilotText").value = pilotSummary();
      $("pilotStatus").textContent =
        observations.includes(2) || observations.includes(3)
          ? "Stop testing and check the original app. Keep recovery files."
          : "Answers last until reset or window close.";
    };
    $("pilotApp").onchange = (e) => {
      pilotApp = e.target.selectedIndex;
      observations.fill(0);
      update();
    };
    pilotChecks.forEach((_, i) => {
      $("pilotCheck" + i).onchange = (e) => {
        observations[i] = e.target.selectedIndex;
        update();
      };
    });
    update();
    return;
  }
  if (action === "original-practice") {
    popup(
      "<h2>Checking temporary cards…</h2>" +
        note("Testing archive and restore in an isolated folder."),
    );
    try {
      rehearsal = await api(action);
    } catch {
      rehearsal = { status: "blocked" };
    }
  }
  if (action === "original-codex-test") {
    popup(
      "<h2>Checking Codex…</h2>" +
        note("Using a temporary profile. Allow up to 75 seconds."),
    );
    try {
      cliResult = (await api(action)).status;
    } catch {
      cliResult = "failed";
    }
  }
  const ok = rehearsal?.status === "passed";
  const codexOK = cliResult === "passed";
  const done = ok && codexOK;
  const problem = (rehearsal && !ok) || (cliResult && !codexOK);
  const title = done
    ? "Both checks passed"
    : problem
      ? "Check the results below"
      : ok || codexOK
        ? "One check passed"
        : "Try archiving without risking your chats";
  const subtitle = done
    ? "Your own conversations stayed where they were. You can close this window."
    : problem
      ? "Only temporary examples were used. Do not try this on a real profile if a check failed."
      : "See how an inactive conversation can leave a sidebar and come back. Each check uses temporary examples. Choose either one.";
  const path = (before, middle, end) =>
    '<div class="practiceSteps">' +
    [before, middle, end]
      .map(
        (text, i) =>
          "<div><small>" +
          ["Before", "After archive", "After undo"][i] +
          "</small><strong>" +
          text +
          "</strong></div>",
      )
      .join("") +
    "</div>";
  popup(
    '<h2 role="status">' +
      title +
      "</h2><p>" +
      subtitle +
      "</p>" +
      line(
        "Claude · Sample conversations",
        "Check that only an old, inactive conversation moves.",
        btn(
          "original-practice",
          rehearsal ? "Run again" : "Run practice",
          "",
          rehearsal ? "secondary" : "primary",
        ),
      ) +
      (ok
        ? '<div class="practicePass"><b>Practice passed</b>' +
          path(
            rehearsal.eligible + rehearsal.protected + " examples",
            rehearsal.archived + " archived",
            rehearsal.restored + " restored",
          ) +
          "<small>The pinned, active, recent and linked examples stayed in place. The restored item matched the original.</small></div>"
        : rehearsal
          ? note(
              "Practice could not be verified. Stop here and record the result.",
            )
          : "") +
      line(
        "Codex · Temporary profile",
        "Check that the installed Codex command can bring a conversation back with its messages intact.",
        btn("original-codex-test", cliResult ? "Run again" : "Test Codex"),
      ) +
      (codexOK
        ? '<div class="practicePass"><b>Codex check passed</b>' +
          path("1 example", "1 archived", "1 restored") +
          "<small>The file returned to its original location with all messages unchanged.</small></div>"
        : cliResult
          ? note(
              cliResult === "unavailable"
                ? "No supported Codex installation found."
                : "Codex check failed. Stop here and record the result.",
            )
          : "") +
      "<p>These checks use temporary files. They do not show or change the sidebars in your apps.</p>" +
      '<details class="pilotExtra"><summary>Optional · Check a disposable account</summary><ol><li>Use an isolated Windows account with fictional data only. Save a test profile in Setup.</li><li>In Sessions, choose apps and review one conversation older than the inactivity limit. Close the app before confirming.</li><li>Reopen the app and check that recent and pinned items stayed visible.</li><li>Close it again, undo the latest batch in Shelf, then reopen it to check messages. Stop if anything differs.</li></ol></details>' +
      '<div class="flex">' +
      btn("close", done ? "Done" : "Close", "", "primary") +
      btn("original-report", "Record test result") +
      "</div>",
  );
}
