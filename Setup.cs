using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Session Shelf Setup")]
[assembly: AssemblyProduct("Session Shelf")]
[assembly: AssemblyFileVersion("27.0.0.0")]

internal static class Setup
{
    private const string AppName = "Session Shelf 27";
    private const string Preview = "Preview27";
    private const string Receipt = ".setup-shortcuts";
    private const string InitialStatus = @"Install location: %LOCALAPPDATA%\SessionShelf\Preview27";
    private const string Executable = "SessionShelf.exe";
    private const string WebViewRequired = "Microsoft Edge WebView2 Runtime is required. Install the Evergreen Runtime, then click Install again.";
    private const string WebViewDownload = "https://developer.microsoft.com/microsoft-edge/webview2/#download-section";

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 2 && (args[0] == "--test-install" || args[0] == "--test-uninstall"))
        {
            try
            {
                string parent = Path.GetFullPath(args[1]);
                string temp = Path.GetFullPath(Path.GetTempPath()).TrimEnd(Path.DirectorySeparatorChar);
                string liveParent = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                if (!parent.StartsWith(temp + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
                    || string.Equals(parent.TrimEnd(Path.DirectorySeparatorChar), liveParent, StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Use a dedicated test directory under the Windows temporary directory.");
                CheckDirectory(parent);
                string root = Path.Combine(parent, "SessionShelf");
                string programs = Path.Combine(parent, "Programs");
                if (args[0] == "--test-install")
                {
                    if (!HasWebView2Runtime())
                        throw new InvalidOperationException(WebViewRequired);
                    WithSetupLock(() => Install(root, programs));
                }
                else
                {
                    WithSetupLock(() => Uninstall(root, programs));
                }
                return 0;
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error.Message);
                return 1;
            }
        }

        if (args.Length != 0)
            return 2;

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using (Icon appIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath))
        using (var window = new SetupWindow { Icon = appIcon })
            Application.Run(window);
        return 0;
    }

    private static bool HasWebView2Runtime()
    {
        const string keyPath = @"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
        foreach (RegistryHive hive in new[] { RegistryHive.LocalMachine, RegistryHive.CurrentUser })
        {
            using (RegistryKey root = RegistryKey.OpenBaseKey(hive, RegistryView.Registry32))
            using (RegistryKey key = root.OpenSubKey(keyPath))
            {
                Version version;
                if (key != null && Version.TryParse(key.GetValue("pv") as string, out version)
                    && version.Major > 0)
                    return true;
            }
        }
        return false;
    }

    private static T WithSetupLock<T>(Func<T> action)
    {
        using (WindowsIdentity identity = WindowsIdentity.GetCurrent())
        using (var mutex = new Mutex(false, "SessionShelf-Preview27-" + identity.User.Value))
        {
            bool acquired;
            try { acquired = mutex.WaitOne(0); }
            catch (AbandonedMutexException) { acquired = true; }
            if (!acquired)
                throw new IOException("Another Session Shelf 27 setup operation is running.");
            try { return action(); }
            finally { mutex.ReleaseMutex(); }
        }
    }

    private static string Install(string root, string programs)
    {
        EnsureDirectory(root);
        EnsureDirectory(programs);
        string destination = Path.Combine(root, Preview);
        string app = Path.Combine(destination, Executable);
        string[] shortcuts = ShortcutPaths(programs);
        string staging = NewWorkDirectory(root);
        try
        {
            ExtractPayload(staging);
            if (ItemExists(destination))
            {
                string receipt = Path.Combine(destination, Receipt);
                bool hasReceipt = ItemExists(receipt);
                RequireIdenticalTree(staging, destination, hasReceipt);
                if (hasReceipt)
                {
                    VerifyShortcuts(shortcuts, receipt);
                    return app;
                }
            }

            foreach (string shortcut in shortcuts)
            {
                if (ItemExists(shortcut))
                    throw new IOException("A shortcut already uses this name: " + shortcut);
            }

            if (!ItemExists(destination))
                Directory.Move(staging, destination);

            var created = new Dictionary<string, string>();
            string pendingReceipt = Path.Combine(root, ".preview27-receipt-" + Guid.NewGuid().ToString("N"));
            try
            {
                CreateShortcut(shortcuts[0], app, "", "Open Session Shelf 27");
                created.Add(shortcuts[0], Fingerprint(shortcuts[0]));
                CreateShortcut(shortcuts[1], app, "--tour", "Open the Session Shelf guided tour");
                created.Add(shortcuts[1], Fingerprint(shortcuts[1]));
                using (var stream = new FileStream(pendingReceipt, FileMode.CreateNew))
                using (var writer = new StreamWriter(stream))
                {
                    foreach (string shortcut in shortcuts)
                        writer.WriteLine(created[shortcut]);
                }
                File.Move(pendingReceipt, Path.Combine(destination, Receipt));
            }
            catch
            {
                foreach (var shortcut in created)
                {
                    if (ItemExists(shortcut.Key) && Fingerprint(shortcut.Key) == shortcut.Value)
                        File.Delete(shortcut.Key);
                }
                throw;
            }
            finally
            {
                if (File.Exists(pendingReceipt))
                    File.Delete(pendingReceipt);
            }
            return app;
        }
        finally
        {
            if (Directory.Exists(staging))
                Directory.Delete(staging, true);
        }
    }

    private static string Uninstall(string root, string programs)
    {
        CheckDirectory(root);
        CheckDirectory(programs);
        string destination = Path.Combine(root, Preview);
        string[] shortcuts = ShortcutPaths(programs);
        RequireRegular(destination, true);
        string staging = NewWorkDirectory(root);
        try
        {
            ExtractPayload(staging);
            return RemoveVerifiedInstall(staging, destination, shortcuts);
        }
        finally
        {
            Directory.Delete(staging, true);
        }
    }

    private static string RemoveVerifiedInstall(string staged, string installed, string[] shortcuts)
    {
        RequireIdenticalTree(staged, installed, true);
        VerifyShortcuts(shortcuts, Path.Combine(installed, Receipt));

        // Move each verified item out of its live location before deleting any files.
        // Each holding directory is on the same volume as the corresponding live item.
        string appHolding = NewWorkDirectory(Path.GetDirectoryName(installed));
        string shortcutHolding = null;
        string quarantinedApp = Path.Combine(appHolding, Preview);
        string[] quarantinedShortcuts = null;
        var movedShortcuts = new List<int>();
        bool movedApp = false;
        bool removing = false;
        try
        {
            shortcutHolding = NewWorkDirectory(Path.GetDirectoryName(shortcuts[0]));
            quarantinedShortcuts = ShortcutPaths(shortcutHolding);
            Directory.Move(installed, quarantinedApp);
            movedApp = true;
            for (int index = 0; index < shortcuts.Length; index++)
            {
                File.Move(shortcuts[index], quarantinedShortcuts[index]);
                movedShortcuts.Add(index);
            }

            RequireIdenticalTree(staged, quarantinedApp, true);
            string receipt = Path.Combine(quarantinedApp, Receipt);
            string[] shortcutHashes = VerifyShortcuts(quarantinedShortcuts, receipt);
            string receiptHash = Fingerprint(receipt);
            removing = true;
            DeleteVerifiedTree(staged, quarantinedApp);
            DeleteVerifiedFile(receipt, receiptHash);
            Directory.Delete(quarantinedApp);
            for (int index = 0; index < quarantinedShortcuts.Length; index++)
                DeleteVerifiedFile(quarantinedShortcuts[index], shortcutHashes[index]);
            return "Session Shelf 27 was removed.";
        }
        catch (Exception error)
        {
            if (!removing)
            {
                try
                {
                    foreach (int index in movedShortcuts)
                        File.Move(quarantinedShortcuts[index], shortcuts[index]);
                    if (movedApp)
                        Directory.Move(quarantinedApp, installed);
                }
                catch (Exception rollbackError)
                {
                    throw new IOException("Setup could not restore the original locations. Check "
                        + appHolding + " and " + shortcutHolding + ". " + rollbackError.Message, error);
                }
                throw;
            }
            throw new IOException("Removal stopped. Remaining files may be in " + appHolding
                + " and " + shortcutHolding + ". " + error.Message, error);
        }
        finally
        {
            RemoveIfEmpty(shortcutHolding);
            RemoveIfEmpty(appHolding);
        }
    }

    private static void DeleteVerifiedTree(string reference, string installed)
    {
        CheckDirectory(installed);
        RequireDefaultStreamOnly(installed);
        foreach (string source in Directory.GetFileSystemEntries(reference))
        {
            string target = Path.Combine(installed, Path.GetFileName(source));
            if (Directory.Exists(source))
            {
                RequireRegular(target, true);
                DeleteVerifiedTree(source, target);
                Directory.Delete(target);
            }
            else
            {
                DeleteVerifiedFile(target, Fingerprint(source));
            }
        }
    }

    private static void DeleteVerifiedFile(string path, string expectedHash)
    {
        CheckDirectory(Path.GetDirectoryName(path));
        if (Fingerprint(path) != expectedHash)
            throw ExistingInstall(path);
        File.Delete(path);
    }

    private static void RemoveIfEmpty(string path)
    {
        if (path == null)
            return;
        try { Directory.Delete(path); }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private static string NewWorkDirectory(string parent)
    {
        string path = Path.Combine(parent, ".session-shelf-preview27-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(path);
        RequireRegular(path, true);
        return path;
    }

    private static string[] ShortcutPaths(string programs)
    {
        return new[] { Path.Combine(programs, AppName + ".lnk"),
            Path.Combine(programs, AppName + " Guided Tour.lnk") };
    }

    private static bool ItemExists(string path)
    {
        try { File.GetAttributes(path); return true; }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
    }

    private static void CheckDirectory(string path)
    {
        string parent = Path.GetDirectoryName(path);
        if (parent != null)
            CheckDirectory(parent);
        RequireRegular(path, true);
    }

    private static void EnsureDirectory(string path)
    {
        string fullPath = Path.GetFullPath(path);
        string parent = Path.GetDirectoryName(fullPath);
        if (parent != null)
            EnsureDirectory(parent);
        Directory.CreateDirectory(fullPath);
        RequireRegular(fullPath, true);
    }

    private static void RequireRegular(string path, bool directory)
    {
        FileAttributes attributes = File.GetAttributes(path);
        if ((attributes & FileAttributes.ReparsePoint) != 0
            || ((attributes & FileAttributes.Directory) != 0) != directory)
            throw new IOException("This path cannot be used safely: " + path);
    }

    private static void ExtractPayload(string staging)
    {
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        using (Stream resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("SessionShelf.Payload.zip"))
        using (var archive = new ZipArchive(resource, ZipArchiveMode.Read))
        {
            foreach (ZipArchiveEntry entry in archive.Entries)
            {
                // Reject Unix symlinks and DOS/Windows reparse points.
                uint attributes = unchecked((uint)entry.ExternalAttributes);
                uint kind = (attributes >> 16) & 0xF000;
                if ((kind != 0 && kind != 0x8000) || (attributes & 0x440) != 0)
                    throw new InvalidDataException("Unsupported item in the installer payload.");

                string[] segments = entry.FullName.Split('/');
                foreach (string segment in segments)
                {
                    if (segment.Length == 0 || segment.EndsWith(".") || segment.EndsWith(" ")
                        || segment.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0
                        || IsDeviceName(segment))
                        throw new InvalidDataException("Invalid filename in the installer payload.");
                }

                string path = Path.GetFullPath(Path.Combine(staging, Path.Combine(segments)));
                if (string.Equals(segments[0], Receipt, StringComparison.OrdinalIgnoreCase)
                    || !path.StartsWith(staging + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
                    || !paths.Add(path))
                    throw new InvalidDataException("Conflicting filename in the installer payload.");

                EnsureDirectory(Path.GetDirectoryName(path));
                using (Stream source = entry.Open())
                using (Stream target = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    source.CopyTo(target);
            }
        }
        RequireRegular(Path.Combine(staging, Executable), false);
    }

    private static bool IsDeviceName(string segment)
    {
        string stem = segment.Split('.')[0].TrimEnd(' ').ToUpperInvariant();
        if (stem == "CON" || stem == "PRN" || stem == "AUX" || stem == "NUL"
            || stem == "CONIN$" || stem == "CONOUT$")
            return true;
        return stem.Length == 4 && (stem.StartsWith("COM") || stem.StartsWith("LPT"))
            && "0123456789¹²³".IndexOf(stem[3]) >= 0;
    }

    private static string Fingerprint(string path)
    {
        RequireRegular(path, false);
        RequireDefaultStreamOnly(path);
        if ((File.GetAttributes(path) & FileAttributes.ReadOnly) != 0)
            throw ExistingInstall(path);
        using (SHA256 hash = SHA256.Create())
        using (Stream stream = File.OpenRead(path))
            return Convert.ToBase64String(hash.ComputeHash(stream));
    }

    private static string[] VerifyShortcuts(string[] shortcuts, string receipt)
    {
        RequireRegular(receipt, false);
        if (new FileInfo(receipt).Length > 128)
            throw ExistingInstall(receipt);
        Fingerprint(receipt);
        string[] hashes = File.ReadAllLines(receipt);
        if (hashes.Length != shortcuts.Length)
            throw ExistingInstall(receipt);
        for (int index = 0; index < hashes.Length; index++)
        {
            if (Fingerprint(shortcuts[index]) != hashes[index])
                throw ExistingInstall(shortcuts[index]);
        }
        return hashes;
    }

    private static void RequireIdenticalTree(string staged, string installed, bool hasReceipt = false)
    {
        RequireRegular(installed, true);
        RequireDefaultStreamOnly(installed);
        string[] entries = Directory.GetFileSystemEntries(staged);
        if (entries.Length + (hasReceipt ? 1 : 0) != Directory.GetFileSystemEntries(installed).Length)
            throw ExistingInstall(installed);
        foreach (string source in entries)
        {
            string destination = Path.Combine(installed, Path.GetFileName(source));
            if (Directory.Exists(source))
                RequireIdenticalTree(source, destination);
            else if (Fingerprint(source) != Fingerprint(destination))
                throw ExistingInstall(installed);
        }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct StreamData
    {
        public long Size;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 296)]
        public string Name;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr FindFirstStreamW(string path, int level, out StreamData data, int flags);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool FindNextStreamW(IntPtr find, out StreamData data);

    [DllImport("kernel32.dll")]
    private static extern bool FindClose(IntPtr find);

    private static void RequireDefaultStreamOnly(string path)
    {
        const int EndOfFile = 38;
        StreamData data;
        IntPtr find = FindFirstStreamW(path, 0, out data, 0);
        if (find == new IntPtr(-1))
        {
            if (Marshal.GetLastWin32Error() == EndOfFile)
                return;
            throw ExistingInstall(path);
        }

        try
        {
            do
            {
                if (data.Name != "::$DATA")
                    throw ExistingInstall(path);
            } while (FindNextStreamW(find, out data));
            if (Marshal.GetLastWin32Error() != EndOfFile)
                throw ExistingInstall(path);
        }
        finally { FindClose(find); }
    }

    private static IOException ExistingInstall(string path)
    {
        return new IOException("Setup could not verify this item: " + path
            + ". Use the original installer for this build and check for modified or extra files.");
    }

    private static void CreateShortcut(string path, string app, string arguments, string description)
    {
        string temporary = Path.Combine(Path.GetDirectoryName(path),
            ".session-shelf-" + Guid.NewGuid().ToString("N") + ".lnk");
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
        try
        {
            dynamic shortcut = shell.CreateShortcut(temporary);
            try
            {
                shortcut.TargetPath = app;
                shortcut.Arguments = arguments;
                shortcut.WorkingDirectory = Path.GetDirectoryName(app);
                shortcut.Description = description;
                shortcut.IconLocation = app + ",0";
                shortcut.Save();
            }
            finally
            {
                Marshal.FinalReleaseComObject(shortcut);
            }
            File.Move(temporary, path);
        }
        finally
        {
            if (File.Exists(temporary))
                File.Delete(temporary);
            Marshal.FinalReleaseComObject(shell);
        }
    }

    private sealed class SetupWindow : Form
    {
        private readonly Label status;
        private readonly Button primary;
        private readonly Button close;
        private readonly Button remove;
        private readonly LinkLabel download;
        private string app;

        public SetupWindow()
        {
            Text = "Session Shelf Setup";
            ClientSize = new Size(530, 340);
            Font = new Font("Segoe UI", 10);
            BackColor = Color.White;
            ForeColor = Color.FromArgb(25, 39, 52);
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            AutoScaleMode = AutoScaleMode.Font;

            var heading = new Label
            {
                Text = AppName,
                Font = new Font("Segoe UI Semibold", 26),
                Location = new Point(30, 26),
                AutoSize = true
            };
            var intro = new Label
            {
                Text = "Install the preview for your Windows account. Open Session Shelf or its guided tour from the Start menu.",
                Bounds = new Rectangle(33, 85, 466, 55)
            };
            status = new Label
            {
                Text = InitialStatus,
                Bounds = new Rectangle(33, 148, 466, 96),
                ForeColor = Color.FromArgb(59, 77, 90)
            };
            download = new LinkLabel
            {
                Text = "Download Microsoft Edge WebView2 Runtime",
                Location = new Point(33, 246),
                AutoSize = true,
                Visible = false
            };
            download.LinkClicked += delegate { Open(WebViewDownload); };

            primary = new Button
            {
                Text = "Install",
                Bounds = new Rectangle(338, 283, 160, 37),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(0, 86, 88),
                ForeColor = Color.White,
                UseVisualStyleBackColor = false
            };
            primary.Click += InstallOrOpen;
            close = new Button
            {
                Text = "Close",
                Bounds = new Rectangle(228, 283, 100, 37),
                DialogResult = DialogResult.Cancel
            };
            remove = new Button
            {
                Text = "Remove Preview 27",
                Bounds = new Rectangle(33, 283, 171, 37)
            };
            remove.Click += RemovePreview;
            Controls.AddRange(new Control[] { heading, intro, status, download, primary, close, remove });
            AcceptButton = primary;
            CancelButton = close;
        }

        private async void InstallOrOpen(object sender, EventArgs eventArgs)
        {
            if (app != null)
            {
                Open(app);
                return;
            }

            SetBusy(true);
            download.Visible = false;
            try
            {
                if (!HasWebView2Runtime())
                {
                    status.Text = WebViewRequired;
                    download.Visible = true;
                    return;
                }

                status.Text = "Installing Session Shelf 27…";
                string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SessionShelf");
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                app = await System.Threading.Tasks.Task.Run(() => WithSetupLock(() => Install(root, programs)));
                status.Text = "Session Shelf 27 and its guided tour are ready in the Start menu.";
                primary.Text = "Open Session Shelf";
            }
            catch (Exception error)
            {
                status.Text = "Setup could not finish. See the details below.";
                MessageBox.Show(this, error.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                SetBusy(false);
            }
        }

        private async void RemovePreview(object sender, EventArgs eventArgs)
        {
            if (MessageBox.Show(this,
                "Turn off Daily care in Home before removing this version. Then close Session Shelf 27 and its guided tour. Remove the verified Preview 27 app files and its two Start menu shortcuts? Settings, session history, backups, older previews, and scheduled tasks will be kept.",
                Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;

            SetBusy(true);
            download.Visible = false;
            status.Text = "Checking the Preview 27 installation…";
            app = null;
            primary.Text = "Install";
            try
            {
                string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SessionShelf");
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                status.Text = await System.Threading.Tasks.Task.Run(() => WithSetupLock(() => Uninstall(root, programs)));
            }
            catch (Exception error)
            {
                status.Text = "Setup could not complete removal.";
                MessageBox.Show(this, error.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                SetBusy(false);
            }
        }

        private void SetBusy(bool busy)
        {
            primary.Enabled = !busy;
            close.Enabled = !busy;
            remove.Enabled = !busy;
            ControlBox = !busy;
        }

        private void Open(string target)
        {
            try
            {
                var start = new ProcessStartInfo(target) { UseShellExecute = true };
                if (target == app)
                    start.WorkingDirectory = Path.GetDirectoryName(app);
                Process.Start(start);
            }
            catch (Exception error)
            {
                MessageBox.Show(this, error.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
    }
}
