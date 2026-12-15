using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Session Shelf Setup")]
[assembly: AssemblyProduct("Session Shelf")]
[assembly: AssemblyFileVersion("14.0.0.0")]

internal static class Setup
{
    private const string AppName = "Session Shelf 14";
    private const string Executable = "SessionShelf.exe";
    private const string WebViewRequired = "Microsoft Edge WebView2 Runtime is required. Install the Evergreen Runtime, then click Install again.";
    private const string WebViewDownload = "https://developer.microsoft.com/microsoft-edge/webview2/#download-section";

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--test-install")
        {
            try
            {
                if (!HasWebView2Runtime())
                    throw new InvalidOperationException(WebViewRequired);
                string parent = Path.GetFullPath(args[1]);
                Install(Path.Combine(parent, "SessionShelf"), Path.Combine(parent, "Programs"));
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
        Application.Run(new SetupWindow());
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

    private static string Install(string root, string programs)
    {
        EnsureDirectory(root);
        string destination = Path.Combine(root, "Preview14");
        string staging = Path.Combine(root, ".preview14-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(staging);

        try
        {
            ExtractPayload(staging);
            try
            {
                Directory.Move(staging, destination);
            }
            catch (IOException)
            {
                if (!Directory.Exists(destination))
                    throw;
                RequireIdenticalTree(staging, destination);
            }

            string app = Path.Combine(destination, Executable);
            EnsureDirectory(programs);
            CreateShortcut(programs, AppName, app, "", "Open Session Shelf 14");
            CreateShortcut(programs, AppName + " Guided Tour", app, "--tour", "Open the Session Shelf guided tour");
            return app;
        }
        finally
        {
            if (Directory.Exists(staging))
                Directory.Delete(staging, true);
        }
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
                if (!path.StartsWith(staging + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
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

    private static void RequireIdenticalTree(string staged, string installed)
    {
        RequireRegular(installed, true);
        string[] entries = Directory.GetFileSystemEntries(staged);
        if (entries.Length != Directory.GetFileSystemEntries(installed).Length)
            throw ExistingInstall(installed);
        foreach (string source in entries)
        {
            string destination = Path.Combine(installed, Path.GetFileName(source));
            if (Directory.Exists(source))
            {
                if (!Directory.Exists(destination))
                    throw ExistingInstall(installed);
                RequireIdenticalTree(source, destination);
            }
            else
            {
                if (!File.Exists(destination))
                    throw ExistingInstall(installed);
                RequireRegular(destination, false);
                using (SHA256 hash = SHA256.Create())
                using (Stream first = File.OpenRead(source))
                using (Stream second = File.OpenRead(destination))
                {
                    if (first.Length != second.Length
                        || Convert.ToBase64String(hash.ComputeHash(first)) != Convert.ToBase64String(hash.ComputeHash(second)))
                        throw ExistingInstall(installed);
                }
            }
        }
    }

    private static IOException ExistingInstall(string path)
    {
        return new IOException("An installation with different files already exists at " + path + ". Setup left it intact.");
    }

    private static void CreateShortcut(string programs, string name, string app, string arguments, string description)
    {
        string path = Path.Combine(programs, name + ".lnk");
        string temporary = Path.Combine(programs, ".session-shelf-" + Guid.NewGuid().ToString("N") + ".lnk");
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

            try
            {
                File.Move(temporary, path);
            }
            catch (IOException)
            {
                if (!File.Exists(path))
                    throw;
                RequireRegular(path, false);
                dynamic existing = shell.CreateShortcut(path);
                try
                {
                    if (!string.Equals((string)existing.TargetPath, app, StringComparison.OrdinalIgnoreCase)
                        || !string.Equals((string)existing.WorkingDirectory, Path.GetDirectoryName(app), StringComparison.OrdinalIgnoreCase)
                        || (string)existing.Arguments != arguments)
                        throw new IOException("A different shortcut already uses this name: " + path);
                }
                finally
                {
                    Marshal.FinalReleaseComObject(existing);
                }
            }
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
                Text = @"Install location: %LOCALAPPDATA%\SessionShelf\Preview14",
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
            Controls.AddRange(new Control[] { heading, intro, status, download, primary, close });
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

            primary.Enabled = false;
            close.Enabled = false;
            ControlBox = false;
            download.Visible = false;
            try
            {
                if (!HasWebView2Runtime())
                {
                    status.Text = WebViewRequired;
                    download.Visible = true;
                    return;
                }

                status.Text = "Installing Session Shelf 14…";
                string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SessionShelf");
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                app = await System.Threading.Tasks.Task.Run(() => Install(root, programs));
                status.Text = "Session Shelf 14 and its guided tour are ready in the Start menu.";
                primary.Text = "Open Session Shelf";
            }
            catch (Exception error)
            {
                status.Text = "Setup could not finish. See the details below.";
                MessageBox.Show(this, error.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                ControlBox = true;
                close.Enabled = true;
                primary.Enabled = true;
            }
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
