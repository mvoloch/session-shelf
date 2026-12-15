# Welcome to Session Shelf · Preview 13

**Your first task is to find a decision you remember but cannot place.** The tour uses ten fictional conversations. You can close it at any time and start again. You do not need an AI subscription, a prompt, a password for an AI account or access to someone else's machine.

## 1 · Get in

- Sign in to GitHub with the account you shared with the person who invited you. Accept the private repository invitation. Open [the pilot download](https://github.com/mvoloch/session-shelf/releases/tag/preview-13) and choose **Source code (zip)**. If you see 404, check your signed-in account and invitation. Send only your GitHub username if access is missing.
- Use Windows 11 x64, the Microsoft Edge WebView2 Runtime, internet for package installation and [Python 3.14 for Windows](https://www.python.org/downloads/windows/). Python 3.12 and 3.13 are also accepted by the installer. Only 3.14 was exercised in the Windows lab. On macOS or Linux, stop here and report your operating system. This preview's desktop requires Windows.
- In Downloads right-click the ZIP, select **Extract All**, then open the extracted folder containing **Install.cmd**. Review the script and **install.py** first. Double-click **Install.cmd** as your normal user. It installs Python packages in a dedicated environment under %LOCALAPPDATA%\SessionShelf\Preview13 and creates two Start menu shortcuts. It does not install a scheduled task. Never disable security controls to run it.
- The **Guided tour** window opens automatically. If a prerequisite is missing, follow the message and run the installer again. If a policy blocks it, stop and report the error without sharing paths or account details.

## 2 · Try the tour

| Do this | What you should see |
| --- | --- |
| Choose **Try search** or press Ctrl+K and enter **release**. | Three Atlas results from Codex, T3 and Claude. |
| Open **Plan the release checklist** and choose **Read session**. | The example asks you to check the rollout plan and owner for each item. No external application opens. |
| Choose **Related timeline**. | The selected session and related work. The release notes are linked. Similarity alone is a suggestion. |
| Return to **Sessions**, clear the search and click the star beside any result. Choose **Favorites**. | The starred conversation appears. Click its star again to undo. |
| Select **Overview** and **Next steps**. Close the window and reopen **Session Shelf 13 - Tour** from Start. | Your examples reset. No AI files were opened. |

**Pause here.** Did you find the same topic across tools without knowing the original date? Tell the person who invited you where you hesitated. This completes the first exercise.

## 3 · Try your own setup only if you want to

Open **Session Shelf 13 - Workspace** from Start. This separate shortcut can read real data, even while example sessions are visible. Use a personal test account and a disposable folder. Keep company data, passwords and private exports out of the pilot.

1. Choose **Discovery → Scan this computer**. Select this computer and review the drives, tools and profiles. Save the smallest useful selection. Detection shows local paths, not proof of an active login. Skip remote pairing on your first run.
2. Choose **Assessment → Assess sources** for selected sources or **Inspect folder** for a disposable local folder. Review skipped entries. A partial report cannot prove that a file is safe to remove. Allocated space means bytes on disk. It is not an estimate of savings.
3. For a safe import use **Overview → Open sessions → JSONL catalog** and select **example.jsonl** in the extracted ZIP folder. For a supported personal account, use **Read sessions** from a saved Discovery selection instead. Open one profile at a time. Local imports replace the current view. Reopen the same source to see saved labels.
4. In **Sessions** search a title, open it and try **Change project**. Assign a sample label. Reopen the same catalog to check persistence. **History** includes archived items. **Notes** are activity excerpts. **Automations** are background runs. **Unassigned** means the project has not been established.
5. **Projects → Organize sessions** lists proposed links only when there is enough evidence. Empty results are fine. Review evidence before accepting. Undo a batch from the same dialog. The inactivity rule requires more than seven full days and a reliable timestamp.
6. Skip **Cleanup**, daily scheduling, live client switching and real backups for this first pilot. For a later supervised exercise on disposable data see [the advanced protocol](PILOT.md). The portable client cannot resume native T3 or Claude Desktop sessions. It does not include another person's private integrations.

## 4 · Finish

Reply privately in your own language with your Windows version, the last step you completed, what you expected, what actually happened, and one thing you would keep or change. If an unexpected account opens, a file changes or a result seems unsafe, stop immediately. Do not send transcripts, logs, screenshots with names, credentials or private folder paths.

To retry, start **Session Shelf 13 - Tour**. To remove this install, close both windows, remove only the two Session Shelf 13 shortcuts using **Open file location** from Start and remove the installation folder named above after checking it contains no personal files. Leave %USERPROFILE%\.session-shelf in place. It may hold real metadata, annotations or quarantine. The original ZIP and extracted source are separate. Python and WebView2 remain available to other applications.
