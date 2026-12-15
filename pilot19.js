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
    "Session Shelf • Preview 19 • Windows pilot",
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
  const result = !rehearsal
    ? ""
    : ok
      ? line(
          "Practice passed",
          rehearsal.archived +
            " archived · " +
            rehearsal.protected +
            " protected · " +
            rehearsal.restored +
            " restored",
        )
      : note(
          "Practice could not be verified. Stop here and record the result.",
        );
  popup(
    "<h2>Test the sidebar safely</h2>" +
      line(
        "1 · Practice with fictional cards",
        "Run the Claude Code card adapter on temporary files. This does not open an app or change your profiles.",
        btn(
          "original-practice",
          rehearsal ? "Run again" : "Run practice",
          "",
          "primary",
        ),
      ) +
      result +
      line(
        "Optional Codex check",
        "Run the installed Codex command on one fictional conversation in a temporary profile. No sign-in required.",
        btn("original-codex-test", "Test Codex"),
      ) +
      (cliResult
        ? note(
            cliResult === "passed"
              ? "Codex archived and restored the test transcript unchanged."
              : cliResult === "unavailable"
                ? "No supported Codex installation found."
                : "Codex check failed. Stop here and record the result.",
          )
        : "") +
      line(
        "2 · Check the original app separately",
        "Only in an isolated Windows account with disposable profiles. In Setup, select a supported profile and save. In Sessions, choose apps and review one conversation inactive for more than seven days. Close the app before confirming. Reopen and compare recent and pinned items. Close again, undo the latest batch and reopen to check messages.",
      ) +
      note(
        "Practice cannot verify what appears in Codex or Claude. If anything differs, stop and record it. No eligible conversations? Mark the step blocked.",
      ) +
      '<div class="flex">' +
      btn("close", "Close") +
      btn("original-report", "Record test result") +
      "</div>",
  );
}
