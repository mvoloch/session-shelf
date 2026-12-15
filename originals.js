let originalReview = null,
  originalSelection = [],
  declinedOriginal = false;

function originalQuestion(saved) {
  if (db.private || db.tour) return "";
  if (declinedOriginal)
    return line(
      "Original sidebars",
      "Off · No recurring changes",
      btn("original-options", "Review options") +
        btn("original-pilot", "Test safely"),
    );
  return panel(
    "Original sidebars",
    line(
      "Would you like to unbloat your Codex or Claude sidebar too?",
      "In the original app · Off by default. Review older chats before archiving. Messages stay available. Test safely uses fictional chats.",
    ) +
      '<div class="filters">' +
      btn("original-skip", "Not now") +
      btn("original-pilot", "Test safely") +
      (saved
        ? btn("original-options", "Choose apps", "", "primary")
        : "<small>Save your plan first. This does not enable changes.</small>") +
      "</div>",
  );
}
function originalItem(r, i, editable) {
  const desc = esc(
    r.tool +
      " · " +
      r.profile +
      " · " +
      new Date(r.activity * 1000).toLocaleString(),
  );
  return (
    '<label class="row">' +
    (editable ? '<input type="checkbox" data-original-item="' + i + '">' : "") +
    '<span class="body wrap"><b>' +
    esc(r.title) +
    "</b><small>" +
    desc +
    "</small><small>" +
    esc(r.ident) +
    "</small></span></label>"
  );
}
async function originalAction(a, v) {
  if (pilotActions.has(a)) return pilotReview(a);
  if (a === "original-skip") {
    declinedOriginal = true;
    draw();
    return;
  }
  if (a === "original-options") {
    originalReview = null;
    const data = await api(a);
    popup(
      "<h2>Choose original sidebars</h2>" +
        note(
          "One-time review. Nothing is preselected. Shelf checks local metadata, transcript integrity and active T3 links. For Claude it checks for duplicate card IDs and recent transcript files across local profiles.",
        ) +
        (data.profiles.length
          ? data.profiles
              .map(
                (p) =>
                  '<label class="row"><input type="checkbox" data-original-profile="' +
                  esc(p.id) +
                  '"><span class="body wrap"><b>' +
                  esc(p.tool + " · " + p.profile) +
                  "</b><small>" +
                  esc(p.path) +
                  "</small></span></label>",
              )
              .join("")
          : note(
              "In Setup, scan this computer and select Codex · Default or Claude Desktop. Choose Review local transcripts later and save. Only supported local Windows profiles are available.",
            )) +
        '<div class="flex">' +
        btn("close", "Cancel") +
        (data.receipt ? btn("original-undo", "Undo latest batch") : "") +
        (data.profiles.length
          ? btn("original-preview", "Review candidates", "", "primary")
          : "") +
        "</div><p id='originalError' role='alert'></p>",
    );
    return;
  }
  if (a === "original-preview" || a === "original-undo") {
    const undo = a === "original-undo";
    const ids = Array.from(
      modal.querySelectorAll("[data-original-profile]:checked"),
      (el) => el.dataset.originalProfile,
    );
    if (!undo && !ids.length) {
      $("originalError").textContent = "Select at least one profile.";
      return;
    }
    try {
      originalReview = await api("original-preview", { ids, undo });
    } catch {
      return popup(
        "<h2>Review unavailable</h2>" +
          note(
            "Check that the original profiles are still selected in Setup and that T3 metadata is accessible. No changes were requested.",
          ) +
          btn("close", "Close"),
      );
    }
    const plan = originalReview;
    popup(
      "<h2>" +
        (undo ? "Review restore" : "Review inactive conversations") +
        "</h2>" +
        note(
          undo
            ? "Restore only unchanged records from the latest batch."
            : "More than " +
                plan.days +
                " full days inactive. Protected and uncertain records are skipped. Select up to 20. Close the selected apps before confirming.",
        ) +
        plan.issues.map(note).join("") +
        (plan.items.length
          ? plan.items.map((r, i) => originalItem(r, i, true)).join("")
          : note(
              "No verified candidates. Check the selected profiles and app availability.",
            )) +
        '<p id="originalError" role="alert"></p><div class="flex">' +
        btn("close", "Cancel") +
        (plan.items.length
          ? btn("original-review", "Review selection", "", "primary")
          : "") +
        "</div>",
    );
    return;
  }
  if (a === "original-review") {
    originalSelection = Array.from(
      modal.querySelectorAll("[data-original-item]:checked"),
      (el) => Number(el.dataset.originalItem),
    );
    if (!originalSelection.length || originalSelection.length > 20) {
      $("originalError").textContent = "Choose between 1 and 20 conversations.";
      return;
    }
    const verb = originalReview.undo ? "Restore" : "Archive";
    popup(
      "<h2>" +
        verb +
        " in the original app?</h2>" +
        note(
          "Close the selected apps first. This changes the actual sidebar. Shelf keeps local recovery records, including original Claude cards, in your Windows profile. Only unchanged items in the latest batch can be undone here.",
        ) +
        originalSelection
          .map((i) => originalItem(originalReview.items[i], i, false))
          .join("") +
        '<div class="flex">' +
        btn("close", "Cancel") +
        btn(
          "original-apply",
          verb + " " + originalSelection.length + " now",
          "",
          "primary",
        ) +
        "</div>",
    );
    return;
  }
  if (a === "original-apply" && originalReview) {
    const { token, undo } = originalReview;
    originalReview = null;
    let result;
    try {
      result = await api(a, { token, undo, indices: originalSelection });
    } catch {
      return popup(
        "<h2>Cannot confirm the result</h2>" +
          note(
            "Check the original client and latest batch. The review may have expired or a profile changed. Do not repeat the action blindly.",
          ) +
          btn("close", "Close"),
      );
    }
    popup(
      "<h2>" +
        result.done +
        " of " +
        result.requested +
        (undo ? " restored" : " archived") +
        "</h2>" +
        note(
          result.reason ||
            "Reopen the original app to verify the sidebar. Refresh or reconnect the source in Shelf.",
        ) +
        '<div class="flex">' +
        btn("close", "Done") +
        btn("original-pilot", "Record test result") +
        btn("original-options", "Review options") +
        "</div>",
    );
  }
}
