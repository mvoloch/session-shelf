# Updating and removing Session Shelf Preview 26

## Update

Close Session Shelf and its guided tour, then open the Preview 26 setup executable and choose **Install**. The installer places Preview 26 under `%LOCALAPPDATA%\SessionShelf\Preview26` for your Windows account. **Session Shelf 26** and **Session Shelf 26 Guided Tour** appear in the Start menu. Your older previews remain available under their own names. Keep this exact setup executable so it can verify the installation during removal.

Previews share settings and catalog data in `%USERPROFILE%\.session-shelf`. Keep a copy of that directory before switching versions if you need to return to your previous settings. An older preview may ignore settings introduced later. Review your settings and saved plan when switching.

## Go back to an older preview

Close Preview 26 and both guided tours. Open the older preview from its own Start menu shortcut. If you set up a daily assessment in Preview 26, open **Activity** in Preview 26 before switching and disable its daily task there if you want that schedule to stop. A task can still point to Preview 26 after removal.

## Remove Preview 26

1. Close Session Shelf 26 and its guided tour.
2. Open the same Preview 26 setup executable used for installation.
3. Choose **Remove Preview 26**, review the confirmation and select **Yes**.

Turn off Daily care under Home → Manage before uninstalling. If already removed, reinstall the same version at the same location to turn off its schedule.

Setup checks that the application folder matches the embedded payload and that both shortcuts match the fingerprints recorded at installation. It removes the verified Preview 26 application files and the two Preview 26 shortcuts. It preserves older previews, shared settings and data, quarantined files, backup repositories, and scheduled tasks.

Setup stops if it finds a missing, changed, redirected, or extra item. Keep any files you added and check the reported path before retrying with the original installer. If a Windows file lock or storage error interrupts removal, Setup may report holding directories containing remaining files. Keep those files until you have reviewed what remains and recovered anything you need.

## Isolated validation

On Windows with Microsoft Edge WebView2 Runtime, run `python -B -m unittest -v test_lifecycle`. The tests build a setup executable containing a dummy payload and create an installation and shortcuts inside a dedicated temporary directory. The `--test-install` and `--test-uninstall` arguments take that existing temporary test directory as their single path argument. They exercise synthetic paths and bypass the graphical confirmation.
