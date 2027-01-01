# RuneLite Account Manager

A lightweight, standalone Windows desktop utility for managing multiple RuneLite `credentials.properties` profiles and launching characters quickly.

## Features
- **Capture Credentials Mode (`ON` / `OFF`)**: Toggles `--insecure-write-credentials` in `%LOCALAPPDATA%\RuneLite\settings.json`.
- **Save Active Character**: Copies `%USERPROFILE%\.runelite\credentials.properties` into `%LOCALAPPDATA%\RuneLite\saved-credentials\<CharacterName>.properties` (auto-fills `JX_DISPLAY_NAME` if present).
- **Character Switcher & Launcher**: Pick any saved character from the dropdown and click **Launch Selected Character** to copy its credentials into `.runelite\credentials.properties` and launch `RuneLite.exe`.
- **Delete & Cleanup**: Delete individual saved characters or remove the active `credentials.properties` file from `.runelite`.

## Security & Privacy
- **100% local & offline**: Makes zero network requests.
- **No external dependencies**: Written in a single C# file (`RuneLiteAccountManager.cs`) using built-in Windows .NET Framework 4.x libraries (`System.Windows.Forms`, `System.Drawing`, `System.Web.Extensions`).
- **Credentials stay on your PC**: Only copies local `.properties` files between `%USERPROFILE%\.runelite\` and `%LOCALAPPDATA%\RuneLite\saved-credentials\`. Never reads, logs, or transmits session tokens.

## Build from Source (Windows 10 / 11)
No Visual Studio or SDK required—Windows includes the C# compiler (`csc.exe`) by default. Just run:

```bat
build.bat
```

This compiles `RuneLiteAccountManager.cs` into `RuneLiteAccountManager.exe`.
