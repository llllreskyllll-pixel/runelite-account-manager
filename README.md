# RuneLite Account Manager (Windows, macOS & Linux)

A lightweight, standalone desktop utility for managing multiple RuneLite `credentials.properties` profiles and launching characters quickly across **Windows 10/11**, **macOS**, and **Linux**.

## Features
- **Capture Credentials Mode (`ON` / `OFF`)**: Toggles `--insecure-write-credentials` in RuneLite's `settings.json`.
- **Save Active Character**: Copies `~/.runelite/credentials.properties` into a dedicated `saved-credentials` folder under the character name (auto-fills `JX_DISPLAY_NAME` if present and watches for live updates).
- **Character Switcher & Multi-Account Launcher**: Pick any saved character from the dropdown and click **Launch Selected Character** to load its credentials and open a new RuneLite instance (`open -n` on macOS for multi-logging, AppImage / Flatpak / native binary on Linux, `RuneLite.exe` on Windows).
- **Delete & Cleanup**: Delete individual saved characters or remove the active `credentials.properties` file from `.runelite`.

---

## Downloads & Usage by Platform

### Windows (10 / 11)
- **Pre-built**: Download **`RuneLiteAccountManager.exe`** from [Releases](../../releases) and double-click it (zero dependencies—uses built-in .NET Framework 4.x).
- **Build from source**: Double-click `build.bat` (uses Windows' built-in `csc.exe` C# compiler; no Visual Studio required).

### macOS
- **Pre-built app bundle**: Download **`RuneLiteAccountManager-macOS.zip`** from [Releases](../../releases), unzip **`RuneLite Account Manager.app`**, and open it.
  - *Note:* Because the app is unsigned, the first time you open it macOS Gatekeeper may ask for confirmation—**Right-click (or Control-click) → Open** (or allow it in **System Settings → Privacy & Security**).
- **Run from source**: Double-click `RuneLiteAccountManager.command` or run:
  ```bash
  python3 runelite_account_manager.py
  ```

### Linux
- **Pre-built archive**: Download **`RuneLiteAccountManager-Linux.tar.gz`** from [Releases](../../releases), extract it, and run `./RuneLiteAccountManager` (or run `./install-desktop-entry.sh` to add it to your desktop app menu).
- **Run from source**:
  ```bash
  chmod +x run-linux.sh
  ./run-linux.sh
  ```
  Uses Tkinter (`python3-tk`) for a native desktop window, and **automatically falls back to a local `127.0.0.1` dark-mode browser UI** if `python3-tk` is not installed—so zero packages are required beyond standard `python3`.

---

## Security & Privacy
- **100% local & offline**: Makes zero external network requests.
- **Zero third-party packages**:
  - Windows (`RuneLiteAccountManager.cs`): single C# file using built-in Windows .NET Framework 4.x libraries.
  - macOS & Linux (`runelite_account_manager.py`): single Python 3 file using only the Python standard library.
- **Credentials stay on your computer**: Saved `.properties` files are stored locally (`%LOCALAPPDATA%\RuneLite\saved-credentials\` on Windows; `~/.runelite/saved-credentials/` with `0700`/`0600` user-only permissions on macOS & Linux).

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for full release history (`v1.1.1`, `v1.1.0`, `v1.0.1`, `v1.0.0`).
