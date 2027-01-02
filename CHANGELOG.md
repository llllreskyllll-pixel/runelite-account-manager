# Changelog

All notable changes to **RuneLite Account Manager** are documented in this file.

---

## [v1.1.1] - 2027-01-01 — Single-Instance Lock

### Added
- **Single-instance enforcement across Windows, macOS, and Linux**:
  - Only **one** instance of **RuneLite Account Manager** can run at a time.
  - Launching the app again while it is already open (even if minimized or behind another window) automatically restores and brings the existing window to the front instead of opening duplicates.

---

## [v1.1.0] - 2027-01-01 — Cross-Platform Support (macOS & Linux)

### Added
- **macOS support (`RuneLiteAccountManager-macOS.zip` & `RuneLiteAccountManager.command`)**:
  - Packaged a double-clickable **`RuneLite Account Manager.app`** macOS application bundle with Unix `0755` executable permissions preserved.
  - Detects RuneLite's `settings.json` in `/Applications/RuneLite.app/Contents/Resources/settings.json` (and `~/Applications/...` or `~/.runelite/launcher/settings.json`).
  - Launches RuneLite via `open -n -a RuneLite.app` so multiple accounts can be opened simultaneously on macOS.
- **Linux support (`RuneLiteAccountManager-Linux.tar.gz` & `run-linux.sh`)**:
  - Supports RuneLite's official AppImage launcher settings path (`~/.runelite/launcher/settings.json`) as well as Flatpak (`net.runelite.RuneLite`).
  - Auto-detects `RuneLite.AppImage` (automatically marking it executable with `chmod +x` if needed), system `runelite` binaries on `PATH`, and Flatpak installs.
  - Includes an optional `install-desktop-entry.sh` script to add **RuneLite Account Manager** to the Linux desktop application menu.
- **Zero-dependency Python 3 implementation (`runelite_account_manager.py`)**:
  - Uses only the Python 3 standard library.
  - Renders a dark-themed native **Tkinter** window when `python3-tk` is installed, with an **automatic `127.0.0.1` localhost browser UI fallback** on minimal Linux/macOS setups without `python3-tk`.
  - Applies `0700` / `0600` user-only permissions to `~/.runelite/saved-credentials/` and saved `.properties` files on macOS and Linux.

---

## [v1.0.1] - 2027-01-01 — Bug Fixes (Paths with Spaces & Live Auto-Refresh)

### Fixed
- **Paths with spaces in `build.bat`**: Quoted `"/win32icon:%~dp0app.ico"` so compiling from Windows user directories or folders containing spaces (e.g., `C:\Users\Your Name\...`) no longer fails in `csc.exe`.
- **`Saved Folder` Explorer launch**: Switched from passing an unquoted path argument to `explorer.exe` to opening the directory directly via `UseShellExecute = true`, fixing paths containing spaces or commas.
- **Stale auto-filled character name**: Fixed an issue where capturing a second character kept the previous character's auto-filled name in the input box on refresh.
- **Fresh RuneLite installations**: Fixed Capture Credentials Mode showing `N/A` on fresh RuneLite installs where `%LOCALAPPDATA%\RuneLite\settings.json` did not exist yet—toggling `ON` now creates `settings.json` automatically.
- **String escaping & dark UI polish**:
  - Fixed `FormatJson` handling of strings ending with an escaped backslash (`\\`).
  - Added full Java `.properties` unescaping (including `\u00A0` non-breaking spaces in OSRS display names).
  - Owner-drew the Windows character dropdown so closed `ComboBox` items always render crisp light-on-dark text on Windows 10/11.

### Added
- **Live `FileSystemWatcher`**: Automatically detects when Jagex Launcher creates or updates `.runelite\credentials.properties` in real time without needing to click **Refresh**.

---

## [v1.0.0] - 2027-01-01 — Initial Release (Windows)

### Added
- Standalone single-file Windows 10/11 desktop app (`RuneLiteAccountManager.exe`, built with built-in .NET Framework 4.x `csc.exe`).
- One-click `--insecure-write-credentials` toggle (`ON` / `OFF`).
- Save, switch, launch, and delete multiple RuneLite character `credentials.properties` profiles, plus one-click active `credentials.properties` removal.
