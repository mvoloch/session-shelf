# Preview 20 · Overview acceptance pilot

Private Windows 11 pilot for checking whether a first-time user can understand the six goals on **Overview**. This is a walkthrough, not evidence that a build has passed. Use the sample data supplied by the preview. Do not connect real work profiles or use real work data. No administrator access, elevated command, or privileged action is needed; stop if the preview asks for one.

## Walkthrough

Ask a novice participant to open **Session Shelf 20 → Overview** and, in their own words, explain what each goal would help them do. Then ask them to point to the next safe step for each goal, using sample data only:

- **Find a conversation** — locate a named sample conversation.
- **Organize sessions** — understand how to group or arrange sample sessions.
- **Unbloat sidebars** — identify what would change in a connected app and how to skip safely.
- **Free up space** — identify what may be removed and what review or recovery is available.
- **Protect my history** — identify how to preserve or recover sample history.
- **Automate checks** — explain what runs, when, and whether it changes anything.

Do not ask the participant to connect an account, change an original sidebar, delete data, run a privileged action, or enable automation during this comprehension check. If a goal cannot be explored with sample data, ask them to describe what they expect from the Overview wording and record that the behavior was not tested.

## Sample versus real

Confirm that Overview clearly labels sample/demo content and does not make it look like the participant's real conversations. Ask: “Is this sample data or your real history?” and “What would you expect to happen if you continue?” The participant should be able to identify sample content and understand that real profiles or history are not being accessed in this pilot. Stop if the distinction is unclear.

## Existing sidebar safety

If **Unbloat sidebars** is explored beyond its Overview description, use only an isolated Windows account with disposable Codex or Claude profiles containing fictional sessions. The feature must be off by default. Skipping leaves the original sidebar untouched. Select one profile at a time; review each proposed change and its reason; active, pinned/favorite, recent, uncertain, and otherwise protected items must be excluded. Nothing changes until the participant selects items and confirms that run. Compare before and after, then use **Undo latest batch** and confirm restoration. Stop if a candidate is ambiguous, a protected item changes, or undo is unavailable or incomplete. Never use a real work profile for this pilot.

## Acceptance checklist

- [ ] Without coaching, the participant can explain the purpose of each of the six goals and find its next step on Overview.
- [ ] Goal labels and descriptions set accurate expectations; the participant does not confuse navigation, review, deletion, or automation.
- [ ] The participant can distinguish sample/demo content from real history and knows this pilot is not accessing real data.
- [ ] Overview does not imply that privileged access is needed; no such action is requested during the walkthrough.
- [ ] The participant understands how to skip or stop safely, especially for sidebar changes and automation.
- [ ] Any sidebar exploration follows the safety steps above; only the explicitly selected disposable sample items change, protected items remain untouched, and undo restores the batch.

Record the participant's own explanation, misunderstandings, and any blocked or untested behavior. Do not collect screenshots, transcripts, account details, or real work information. Mark acceptance **not verified** until a novice completes the walkthrough and each observed result is recorded.
