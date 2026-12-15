# Contributing

Use fictional files and identifiers. Keep private application settings outside the repository. Test on Windows with Python, WebView2 and pywebview using the README commands. Include failure cases for unexpected paths, duplicate identities, concurrent writes and interrupted recovery where relevant.

Keep discovery read-only. Each new cleanup rule needs a narrow scope, a preview, a restore test and a reason to believe that only regenerable content is affected. Never infer safe deletion from a name, age or similarity alone.

## Design for a first visit

Start with the person's goal. Use the same English name in navigation, headings, instructions and results. Give each decision one clear primary action. Keep technical identifiers available on demand. If a prerequisite is missing, offer the step that satisfies it.

Before a change, say where it applies (Shelf, the original app or files on disk), what will happen and whether it can be undone. Name the action on the confirmation button. Keep warnings visible, including partial coverage and recovery deadlines. Show the outcome where the user is looking, even inside a dialog.

Check the smallest supported window and a wide one. Use the keyboard, cancel midway and retry. Verify the search survives a switch to Timeline. Run the [first visit pilot](PILOT23.md) with someone new before claiming that the experience is intuitive. Record where they hesitate without collecting private content.
