# Updating and removing Session Shelf Preview 25

## Update

Close Session Shelf and its guided tour, then open the Preview 25 setup executable and choose **Install**. The installer places Preview 25 under `%LOCALAPPDATA%\SessionShelf\Preview25` for your Windows account. **Session Shelf 25** and **Session Shelf 25 Guided Tour** appear in the Start menu. Your older previews remain available under their own names. Keep this exact setup executable so it can verify the installation during removal.

Previews share settings and catalog data in `%USERPROFILE%\.session-shelf`. Keep a copy of that directory before switching versions if you need to return to your previous settings. An older preview may ignore settings introduced later. Review your settings and saved plan when switching.

## Go back to an older preview

Close Preview 25 and both guided tours. Open the older preview from its own Start menu shortcut. If you set up a daily assessment in Preview 25, open **Activity** in Preview 25 before switching and disable its daily task there if you want that schedule to stop. A task can still point to Preview 25 after removal.

## Remove Preview 25

1. Close Session Shelf 25 and its guided tour.
2. Open the same Preview 25 setup executable used for installation.
3. Choose **Remove Preview 25**, review the confirmation and select **Yes**.

Setup checks that the application folder matches the embedded payload and that both shortcuts match the fingerprints recorded at installation. It removes the verified Preview 25 application files and the two Preview 25 shortcuts. It preserves older previews, shared settings and data, quarantined files, backup repositories, and scheduled tasks.

Setup stops if it finds a missing, changed, redirected, or extra item. Keep any files you added and check the reported path before retrying with the original installer. If a Windows file lock or storage error interrupts removal, Setup may report holding directories containing remaining files. Keep those files until you have reviewed what remains and recovered anything you need.

## Isolated validation

On Windows with Microsoft Edge WebView2 Runtime, run `python -B -m unittest -v test_lifecycle`. The tests build a setup executable containing a dummy payload and create an installation and shortcuts inside a dedicated temporary directory. The `--test-install` and `--test-uninstall` arguments take that existing temporary test directory as their single path argument. They exercise synthetic paths and bypass the graphical confirmation.
