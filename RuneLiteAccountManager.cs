using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;

class RuneLiteAccountManager : Form
{
    private const string CredArg = "--insecure-write-credentials";

    private readonly string _userProfile;
    private readonly string _localAppData;
    private readonly string _rlDataDir;
    private readonly string _rlAppDir;
    private readonly string _activeCredsPath;
    private readonly string _settingsPath;
    private readonly string _vaultDir;
    private readonly string _customExeConfigPath;

    private Button _btnToggleCreds;
    private Label _lblActiveStatus;
    private TextBox _txtCharName;
    private Button _btnSaveCurrent;
    private Button _btnRemoveActive;
    private ComboBox _cmbCharacters;
    private Button _btnDeleteChar;
    private Button _btnLaunch;
    private Label _lblStatus;

    private readonly Color _bgDark = Color.FromArgb(28, 30, 36);
    private readonly Color _cardDark = Color.FromArgb(39, 42, 51);
    private readonly Color _inputDark = Color.FromArgb(24, 26, 31);
    private readonly Color _textPrimary = Color.FromArgb(240, 242, 246);
    private readonly Color _textMuted = Color.FromArgb(156, 163, 175);
    private readonly Color _green = Color.FromArgb(22, 163, 74);
    private readonly Color _red = Color.FromArgb(220, 38, 38);
    private readonly Color _gold = Color.FromArgb(234, 179, 8);

    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new RuneLiteAccountManager());
    }

    public RuneLiteAccountManager()
    {
        _userProfile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        _localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        _rlDataDir = Path.Combine(_userProfile, ".runelite");
        _rlAppDir = Path.Combine(_localAppData, "RuneLite");
        _activeCredsPath = Path.Combine(_rlDataDir, "credentials.properties");
        _settingsPath = Path.Combine(_rlAppDir, "settings.json");
        _vaultDir = Path.Combine(_rlAppDir, "saved-credentials");
        _customExeConfigPath = Path.Combine(_vaultDir, ".runelite-path.txt");

        Directory.CreateDirectory(_vaultDir);

        InitUI();
        RefreshAll();
    }

    private void InitUI()
    {
        Text = "RuneLite Account Manager";
        ClientSize = new Size(460, 405);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = _bgDark;
        ForeColor = _textPrimary;
        Font = new Font("Segoe UI", 9.5f);

        try
        {
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        }
        catch { }

        // Header
        var lblTitle = new Label
        {
            Text = "RuneLite Account Manager",
            Font = new Font("Segoe UI", 14f, FontStyle.Bold),
            ForeColor = _gold,
            Location = new Point(18, 14),
            AutoSize = true
        };
        Controls.Add(lblTitle);

        var lblSub = new Label
        {
            Text = "Save, switch, and launch multiple RuneLite characters",
            Font = new Font("Segoe UI", 8.5f),
            ForeColor = _textMuted,
            Location = new Point(20, 42),
            AutoSize = true
        };
        Controls.Add(lblSub);

        // Card 1: Capture Credentials Toggle
        var cardCapture = CreateCard(18, 68, 424, 54);
        var lblCapture = new Label
        {
            Text = "Capture Credentials Mode\r\n(--insecure-write-credentials)",
            Font = new Font("Segoe UI", 8.5f),
            ForeColor = _textPrimary,
            Location = new Point(12, 10),
            Size = new Size(270, 34)
        };
        cardCapture.Controls.Add(lblCapture);

        _btnToggleCreds = CreateFlatButton("OFF", 312, 11, 98, 32, _red, Color.White);
        _btnToggleCreds.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
        _btnToggleCreds.Click += (s, e) => OnToggleCreds();
        cardCapture.Controls.Add(_btnToggleCreds);
        Controls.Add(cardCapture);

        // Card 2: Save Current Character
        var cardSave = CreateCard(18, 134, 424, 102);
        var lblSaveHeader = new Label
        {
            Text = "ACTIVE CREDENTIALS (.runelite\\credentials.properties)",
            Font = new Font("Segoe UI", 7.8f, FontStyle.Bold),
            ForeColor = _textMuted,
            Location = new Point(12, 10),
            AutoSize = true
        };
        cardSave.Controls.Add(lblSaveHeader);

        _lblActiveStatus = new Label
        {
            Text = "Checking...",
            Font = new Font("Segoe UI", 8.8f),
            ForeColor = _textPrimary,
            Location = new Point(12, 30),
            Size = new Size(310, 20)
        };
        cardSave.Controls.Add(_lblActiveStatus);

        var btnRefreshActive = CreateFlatButton("Refresh", 342, 26, 68, 24, Color.FromArgb(58, 62, 74), _textPrimary);
        btnRefreshActive.Font = new Font("Segoe UI", 8f);
        btnRefreshActive.Click += (s, e) => { RefreshAll(); SetStatus("Refreshed."); };
        cardSave.Controls.Add(btnRefreshActive);

        _txtCharName = new TextBox
        {
            Location = new Point(12, 60),
            Size = new Size(194, 28),
            BackColor = _inputDark,
            ForeColor = _textPrimary,
            BorderStyle = BorderStyle.FixedSingle,
            Font = new Font("Segoe UI", 9.5f)
        };
        cardSave.Controls.Add(_txtCharName);

        _btnSaveCurrent = CreateFlatButton("Save Copy", 214, 58, 92, 29, _green, Color.White);
        _btnSaveCurrent.Click += (s, e) => OnSaveCurrent();
        cardSave.Controls.Add(_btnSaveCurrent);

        _btnRemoveActive = CreateFlatButton("Remove File", 314, 58, 96, 29, Color.FromArgb(127, 29, 29), Color.White);
        _btnRemoveActive.Click += (s, e) => OnRemoveActive();
        cardSave.Controls.Add(_btnRemoveActive);
        Controls.Add(cardSave);

        // Card 3: Saved Characters & Launch
        var cardLaunch = CreateCard(18, 248, 424, 112);
        var lblSavedHeader = new Label
        {
            Text = "SAVED CHARACTERS",
            Font = new Font("Segoe UI", 7.8f, FontStyle.Bold),
            ForeColor = _textMuted,
            Location = new Point(12, 10),
            AutoSize = true
        };
        cardLaunch.Controls.Add(lblSavedHeader);

        _cmbCharacters = new ComboBox
        {
            Location = new Point(12, 32),
            Size = new Size(306, 28),
            DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = _inputDark,
            ForeColor = _textPrimary,
            FlatStyle = FlatStyle.Flat,
            Font = new Font("Segoe UI", 9.5f)
        };
        cardLaunch.Controls.Add(_cmbCharacters);

        _btnDeleteChar = CreateFlatButton("Delete", 326, 31, 84, 27, _red, Color.White);
        _btnDeleteChar.Click += (s, e) => OnDeleteCharacter();
        cardLaunch.Controls.Add(_btnDeleteChar);

        _btnLaunch = CreateFlatButton("Launch Selected Character", 12, 68, 398, 33, _gold, Color.FromArgb(20, 20, 24));
        _btnLaunch.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
        _btnLaunch.Click += (s, e) => OnLaunchSelected();
        cardLaunch.Controls.Add(_btnLaunch);
        Controls.Add(cardLaunch);

        // Footer
        _lblStatus = new Label
        {
            Text = "Ready.",
            Font = new Font("Segoe UI", 8.5f),
            ForeColor = _textMuted,
            Location = new Point(18, 374),
            Size = new Size(330, 20)
        };
        Controls.Add(_lblStatus);

        var lnkFolder = new LinkLabel
        {
            Text = "Saved Folder",
            Font = new Font("Segoe UI", 8.5f),
            LinkColor = _gold,
            ActiveLinkColor = Color.White,
            Location = new Point(358, 374),
            AutoSize = true
        };
        lnkFolder.Click += (s, e) =>
        {
            Directory.CreateDirectory(_vaultDir);
            Process.Start("explorer.exe", _vaultDir);
        };
        Controls.Add(lnkFolder);
    }

    private Panel CreateCard(int x, int y, int w, int h)
    {
        return new Panel
        {
            Location = new Point(x, y),
            Size = new Size(w, h),
            BackColor = _cardDark
        };
    }

    private Button CreateFlatButton(string text, int x, int y, int w, int h, Color bg, Color fg)
    {
        var btn = new Button
        {
            Text = text,
            Location = new Point(x, y),
            Size = new Size(w, h),
            BackColor = bg,
            ForeColor = fg,
            FlatStyle = FlatStyle.Flat,
            Cursor = Cursors.Hand
        };
        btn.FlatAppearance.BorderSize = 0;
        return btn;
    }

    private void RefreshAll()
    {
        RefreshCaptureButton();
        RefreshActiveStatus();
        RefreshCharacterList();
    }

    private void RefreshCaptureButton()
    {
        if (!File.Exists(_settingsPath))
        {
            _btnToggleCreds.Text = "N/A";
            _btnToggleCreds.BackColor = Color.FromArgb(75, 85, 99);
            _btnToggleCreds.Enabled = false;
            return;
        }

        _btnToggleCreds.Enabled = true;
        bool isOn = IsCaptureOn();
        _btnToggleCreds.Text = isOn ? "ON" : "OFF";
        _btnToggleCreds.BackColor = isOn ? _green : _red;
    }

    private void RefreshActiveStatus()
    {
        if (File.Exists(_activeCredsPath))
        {
            string detected = TryReadDisplayName(_activeCredsPath);
            if (!string.IsNullOrEmpty(detected))
            {
                _lblActiveStatus.Text = "Active file found: " + detected;
                if (string.IsNullOrWhiteSpace(_txtCharName.Text))
                    _txtCharName.Text = detected;
            }
            else
            {
                _lblActiveStatus.Text = "Active file found (enter a name below)";
            }
            _lblActiveStatus.ForeColor = Color.FromArgb(74, 222, 128);
            _btnSaveCurrent.Enabled = true;
            _btnRemoveActive.Enabled = true;
        }
        else
        {
            _lblActiveStatus.Text = "No active credentials.properties in .runelite";
            _lblActiveStatus.ForeColor = _textMuted;
            _btnSaveCurrent.Enabled = false;
            _btnRemoveActive.Enabled = false;
        }
    }

    private void RefreshCharacterList(string selectName = null)
    {
        string previous = selectName ?? (_cmbCharacters.SelectedItem as string);
        _cmbCharacters.Items.Clear();

        Directory.CreateDirectory(_vaultDir);
        var files = Directory.GetFiles(_vaultDir, "*.properties")
            .Select(f => Path.GetFileNameWithoutExtension(f))
            .OrderBy(n => n, StringComparer.OrdinalIgnoreCase)
            .ToList();

        foreach (string name in files)
            _cmbCharacters.Items.Add(name);

        if (_cmbCharacters.Items.Count > 0)
        {
            int idx = previous != null ? _cmbCharacters.Items.IndexOf(previous) : -1;
            _cmbCharacters.SelectedIndex = idx >= 0 ? idx : 0;
            _btnLaunch.Enabled = true;
            _btnDeleteChar.Enabled = true;
        }
        else
        {
            _btnLaunch.Enabled = false;
            _btnDeleteChar.Enabled = false;
        }
    }

    private void OnToggleCreds()
    {
        try
        {
            var serializer = new JavaScriptSerializer();
            var dict = serializer.Deserialize<Dictionary<string, object>>(File.ReadAllText(_settingsPath, Encoding.UTF8));
            if (dict == null) dict = new Dictionary<string, object>();

            var list = GetClientArgs(dict);
            bool isOn;
            if (list.Contains(CredArg))
            {
                list.RemoveAll(a => string.Equals(a, CredArg, StringComparison.Ordinal));
                isOn = false;
            }
            else
            {
                list.Add(CredArg);
                isOn = true;
            }

            dict["clientArguments"] = list;
            File.WriteAllText(_settingsPath, FormatJson(serializer.Serialize(dict)), new UTF8Encoding(false));
            RefreshCaptureButton();
            SetStatus(isOn ? "Capture mode ON (launch via Jagex Launcher to generate file)." : "Capture mode OFF.");
        }
        catch (Exception ex)
        {
            MessageBox.Show("Failed to update settings.json:\n" + ex.Message, "Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private void OnSaveCurrent()
    {
        if (!File.Exists(_activeCredsPath))
        {
            RefreshActiveStatus();
            MessageBox.Show("No credentials.properties found in .runelite.\nTurn Capture Mode ON and launch your character through Jagex Launcher first.",
                "No Active Credentials", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }

        string rawName = (_txtCharName.Text ?? "").Trim();
        if (string.IsNullOrEmpty(rawName))
        {
            MessageBox.Show("Please enter a character name first.", "Name Required", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            _txtCharName.Focus();
            return;
        }

        string safeName = SanitizeFileName(rawName);
        if (string.IsNullOrEmpty(safeName))
        {
            MessageBox.Show("Character name contains only invalid characters.", "Invalid Name", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }

        string destPath = Path.Combine(_vaultDir, safeName + ".properties");
        if (File.Exists(destPath))
        {
            var res = MessageBox.Show("A saved character named \"" + safeName + "\" already exists.\nOverwrite it with the current credentials?",
                "Overwrite Character?", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (res != DialogResult.Yes) return;
        }

        try
        {
            File.Copy(_activeCredsPath, destPath, true);
            _txtCharName.Text = "";
            RefreshCharacterList(safeName);
            SetStatus("Saved \"" + safeName + "\"!");
        }
        catch (Exception ex)
        {
            MessageBox.Show("Failed to save credentials:\n" + ex.Message, "Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private void OnRemoveActive()
    {
        if (!File.Exists(_activeCredsPath))
        {
            RefreshActiveStatus();
            return;
        }

        var res = MessageBox.Show("Delete the active credentials.properties file from .runelite?\n(Your saved copies will NOT be affected.)",
            "Remove Active Credentials", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
        if (res != DialogResult.Yes) return;

        try
        {
            File.Delete(_activeCredsPath);
            _txtCharName.Text = "";
            RefreshActiveStatus();
            SetStatus("Removed active credentials.properties.");
        }
        catch (Exception ex)
        {
            MessageBox.Show("Failed to remove active credentials.properties:\n" + ex.Message, "Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private void OnDeleteCharacter()
    {
        string selected = _cmbCharacters.SelectedItem as string;
        if (string.IsNullOrEmpty(selected)) return;

        var res = MessageBox.Show("Delete saved character \"" + selected + "\"?",
            "Delete Character", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
        if (res != DialogResult.Yes) return;

        try
        {
            string target = Path.Combine(_vaultDir, selected + ".properties");
            if (File.Exists(target)) File.Delete(target);
            RefreshCharacterList();
            SetStatus("Deleted \"" + selected + "\".");
        }
        catch (Exception ex)
        {
            MessageBox.Show("Failed to delete character:\n" + ex.Message, "Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private void OnLaunchSelected()
    {
        string selected = _cmbCharacters.SelectedItem as string;
        if (string.IsNullOrEmpty(selected)) return;

        string savedFile = Path.Combine(_vaultDir, selected + ".properties");
        if (!File.Exists(savedFile))
        {
            MessageBox.Show("Saved file for \"" + selected + "\" was not found.", "Missing File", MessageBoxButtons.OK, MessageBoxIcon.Error);
            RefreshCharacterList();
            return;
        }

        string runeliteExe = FindRuneLiteExe();
        if (string.IsNullOrEmpty(runeliteExe))
        {
            using (var ofd = new OpenFileDialog
            {
                Title = "Locate RuneLite.exe",
                Filter = "RuneLite Executable (RuneLite.exe)|RuneLite.exe|All Executables (*.exe)|*.exe"
            })
            {
                if (ofd.ShowDialog() != DialogResult.OK) return;
                runeliteExe = ofd.FileName;
                File.WriteAllText(_customExeConfigPath, runeliteExe, new UTF8Encoding(false));
            }
        }

        try
        {
            Directory.CreateDirectory(_rlDataDir);
            File.Copy(savedFile, _activeCredsPath, true);

            Process.Start(new ProcessStartInfo
            {
                FileName = runeliteExe,
                WorkingDirectory = Path.GetDirectoryName(runeliteExe),
                UseShellExecute = true
            });

            RefreshActiveStatus();
            SetStatus("Loaded \"" + selected + "\" and launched RuneLite.");
        }
        catch (Exception ex)
        {
            MessageBox.Show("Failed to launch RuneLite:\n" + ex.Message, "Launch Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private string FindRuneLiteExe()
    {
        var candidates = new List<string>
        {
            Path.Combine(_rlAppDir, "RuneLite.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "RuneLite", "RuneLite.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "RuneLite", "RuneLite.exe")
        };

        if (File.Exists(_customExeConfigPath))
        {
            string saved = File.ReadAllText(_customExeConfigPath, Encoding.UTF8).Trim();
            if (!string.IsNullOrEmpty(saved)) candidates.Insert(0, saved);
        }

        return candidates.FirstOrDefault(File.Exists);
    }

    private string TryReadDisplayName(string propertiesPath)
    {
        try
        {
            foreach (string line in File.ReadAllLines(propertiesPath, Encoding.UTF8))
            {
                if (line.StartsWith("JX_DISPLAY_NAME=", StringComparison.OrdinalIgnoreCase))
                {
                    return line.Substring("JX_DISPLAY_NAME=".Length).Replace("\\ ", " ").Trim();
                }
            }
        }
        catch { }
        return null;
    }

    private string SanitizeFileName(string name)
    {
        char[] invalid = Path.GetInvalidFileNameChars();
        var sb = new StringBuilder();
        foreach (char c in name)
        {
            if (Array.IndexOf(invalid, c) < 0) sb.Append(c);
        }
        return sb.ToString().Trim().TrimEnd('.');
    }

    private bool IsCaptureOn()
    {
        try
        {
            var serializer = new JavaScriptSerializer();
            var dict = serializer.Deserialize<Dictionary<string, object>>(File.ReadAllText(_settingsPath, Encoding.UTF8));
            return GetClientArgs(dict).Contains(CredArg);
        }
        catch { return false; }
    }

    private List<string> GetClientArgs(Dictionary<string, object> dict)
    {
        var result = new List<string>();
        object raw;
        if (dict != null && dict.TryGetValue("clientArguments", out raw) && raw is IEnumerable && !(raw is string))
        {
            foreach (object item in (IEnumerable)raw)
                if (item != null) result.Add(item.ToString());
        }
        return result;
    }

    private void SetStatus(string msg)
    {
        _lblStatus.Text = msg;
    }

    private static string FormatJson(string json)
    {
        var sb = new StringBuilder();
        int indent = 0;
        bool inQuotes = false;
        for (int i = 0; i < json.Length; i++)
        {
            char ch = json[i];
            if (ch == '"' && (i == 0 || json[i - 1] != '\\')) inQuotes = !inQuotes;
            if (inQuotes) { sb.Append(ch); continue; }

            switch (ch)
            {
                case '{':
                case '[':
                    sb.Append(ch);
                    if (i + 1 < json.Length && ((ch == '{' && json[i + 1] == '}') || (ch == '[' && json[i + 1] == ']')))
                    {
                        sb.Append(json[++i]);
                    }
                    else
                    {
                        sb.AppendLine();
                        sb.Append(new string(' ', ++indent * 2));
                    }
                    break;
                case '}':
                case ']':
                    sb.AppendLine();
                    sb.Append(new string(' ', --indent * 2));
                    sb.Append(ch);
                    break;
                case ',':
                    sb.Append(ch);
                    sb.AppendLine();
                    sb.Append(new string(' ', indent * 2));
                    break;
                case ':':
                    sb.Append(": ");
                    break;
                default:
                    if (!char.IsWhiteSpace(ch)) sb.Append(ch);
                    break;
            }
        }
        return sb.ToString();
    }
}
