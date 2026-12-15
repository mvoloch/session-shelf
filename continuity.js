function continuityActions(r) {
  const links = [];
  if (Number.isInteger(r.primaryUid))
    links.push([r.primaryUid, "Main conversation"]);
  for (const index of r.copyUids || []) links.push([index, "Linked copy"]);
  const evidence = db.batch?.suggestions?.find((x) => x.uid === r.uid);
  return (
    (links.length
      ? "<section><h3>Also in your library</h3>" +
        links
          .map(([i, kind]) => {
            const alt = db.rows[i];
            return line(
              kind + " · " + alt.source,
              alt.title,
              btn("detail", "View", i),
            );
          })
          .join("") +
        "<small>Linked by session identity. Each original stays in place.</small></section>"
      : "") +
    (evidence
      ? line(
          "Suggested project · " + evidence.project,
          evidence.reason + " · " + evidence.confidence + " confidence",
          btn("assign", "Review", r.uid),
        )
      : "") +
    (!db.tour && !["archive", "turn"].includes(r.kind)
      ? '<div class="flex">' +
        btn("transfer", "Continue in another app", r.uid) +
        "</div>"
      : "")
  );
}

async function transferAction(a, r) {
  if (a === "transfer") {
    popup(
      "<h2>Continue in another app</h2><p>Write a short note to paste into a new chat. No messages or files are attached. Keep work and personal accounts separate.</p>" +
        '<label>What did you decide?<textarea class="noteField" id="summary" maxlength="2000" rows="4" placeholder="Decisions and open questions"></textarea></label>' +
        '<label>What should happen next?<textarea class="noteField" id="nextStep" maxlength="1000" rows="2" placeholder="One concrete next step"></textarea></label>' +
        '<label class="flex"><input type="checkbox" id="includeLabels"> Include title, project and source</label>' +
        '<div class="flex">' +
        btn("detail", "Back", r.uid) +
        btn("transfer-preview", "Review note", r.uid, "primary") +
        '</div><p role="alert" id="noteError"></p><div id="notePreview"></div>',
    );
    for (const id of ["summary", "nextStep", "includeLabels"])
      $(id).oninput = () => {
        $("notePreview").replaceChildren();
        $("noteError").textContent = "";
      };
    $("summary").focus();
    return;
  }
  if (a === "transfer-preview") {
    const args = {
      uid: r.uid,
      summary: $("summary").value,
      step: $("nextStep").value,
      labels: $("includeLabels").checked,
    };
    if (!args.summary.trim() || !args.step.trim()) {
      $("noteError").textContent = "Complete both fields before reviewing.";
      return;
    }
    try {
      const value = await api("handoff", args);
      if (
        !$("notePreview") ||
        args.summary !== $("summary").value ||
        args.step !== $("nextStep").value ||
        args.labels !== $("includeLabels").checked
      )
        return;
      $("notePreview").innerHTML =
        '<pre id="draftText">' +
        esc(value) +
        "</pre><p>Check for sensitive information. Your clipboard may sync across devices. Nothing is sent automatically.</p>" +
        btn("transfer-copy", "Copy reviewed note", r.uid, "primary");
      $("draftText").scrollIntoView({ block: "nearest" });
    } catch {
      if ($("noteError"))
        $("noteError").textContent =
          "Check the note for credentials or excessive length. Remove sensitive details and retry.";
    }
    return;
  }
  if (a === "transfer-copy" && $("draftText")) {
    const el = document.createElement("textarea");
    el.value = $("draftText").textContent;
    modal.append(el);
    el.select();
    try {
      if (!document.execCommand("copy")) throw Error("Clipboard");
      $("noteError").textContent =
        "Copied. Check the destination account before pasting.";
    } finally {
      el.remove();
    }
  }
}
