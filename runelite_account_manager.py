#!/usr/bin/env python3
"""
RuneLite Account Manager (macOS & Linux / Cross-Platform)
100% local, zero third-party dependencies (Python 3 standard library only).
Uses Tkinter desktop GUI when available, with an automatic localhost (127.0.0.1)
web UI fallback on systems where python3-tk is not installed.
"""

import json
import os
import platform
import re
import secrets
import shutil
import stat
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

CRED_ARG = "--insecure-write-credentials"
SYSTEM = platform.system()  # 'Darwin', 'Linux', or 'Windows'


class AccountManagerBackend:
    def __init__(self):
        self.home = Path.home()
        self.rl_data_dir = self.home / ".runelite"
        self.active_creds_path = self.rl_data_dir / "credentials.properties"

        if SYSTEM == "Windows":
            local_app_data = Path(os.environ.get("LOCALAPPDATA", self.home / "AppData" / "Local"))
            self.rl_app_dir = local_app_data / "RuneLite"
            self.vault_dir = self.rl_app_dir / "saved-credentials"
        else:
            self.rl_app_dir = self.rl_data_dir / "launcher"
            self.vault_dir = self.rl_data_dir / "saved-credentials"

        self.custom_exe_config = self.vault_dir / ".runelite-path.txt"
        self.lock_file_path = self.vault_dir / ".instance.lock"
        self.focus_signal_path = self.vault_dir / ".focus.signal"
        self.web_url_path = self.vault_dir / ".web.url"
        self._lock_handle = None
        self._ensure_vault_dir()

    def acquire_single_instance(self) -> bool:
        self._ensure_vault_dir()
        f = open(self.lock_file_path, "a+", encoding="utf-8")
        try:
            if SYSTEM == "Windows":
                import msvcrt

                f.seek(0)
                if os.path.getsize(self.lock_file_path) == 0:
                    f.write("1")
                    f.flush()
                    f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._lock_handle = f
            try:
                self.focus_signal_path.unlink(missing_ok=True)
            except Exception:
                pass
            return True
        except (BlockingIOError, OSError):
            f.close()
            try:
                self.focus_signal_path.write_text("focus", encoding="utf-8")
            except Exception:
                pass
            return False

    def _ensure_vault_dir(self):
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        if SYSTEM != "Windows":
            try:
                os.chmod(self.vault_dir, 0o700)
            except OSError:
                pass

    def _secure_file(self, path: Path):
        if SYSTEM != "Windows":
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass

    def get_settings_paths(self):
        """Return candidate settings.json paths in priority order for the current OS."""
        if SYSTEM == "Windows":
            return [self.rl_app_dir / "settings.json"]

        if SYSTEM == "Darwin":
            candidates = []
            for app_root in [Path("/Applications/RuneLite.app"), self.home / "Applications" / "RuneLite.app"]:
                res_dir = app_root / "Contents" / "Resources"
                if res_dir.is_dir() and os.access(res_dir, os.W_OK):
                    candidates.append(res_dir / "settings.json")
            candidates.append(self.rl_data_dir / "launcher" / "settings.json")
            return candidates

        # Linux: AppImage mounts read-only so RuneLite stores settings in ~/.runelite/launcher/settings.json
        candidates = [self.rl_data_dir / "launcher" / "settings.json"]
        flatpak_settings = (
            self.home / ".var" / "app" / "net.runelite.RuneLite" / "data" / ".runelite" / "launcher" / "settings.json"
        )
        if flatpak_settings.parent.exists() or (self.home / ".var" / "app" / "net.runelite.RuneLite").exists():
            candidates.append(flatpak_settings)
        return candidates

    def primary_settings_path(self) -> Path:
        paths = self.get_settings_paths()
        for p in paths:
            if p.exists():
                return p
        return paths[0]

    def is_capture_on(self) -> bool:
        for p in self.get_settings_paths():
            if p.exists():
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    args = data.get("clientArguments") or []
                    if isinstance(args, list) and CRED_ARG in args:
                        return True
                except Exception:
                    pass
        return False

    def toggle_capture(self) -> bool:
        currently_on = self.is_capture_on()
        new_state = not currently_on

        target_paths = [p for p in self.get_settings_paths() if p.exists()]
        if not target_paths:
            target_paths = [self.primary_settings_path()]

        for p in target_paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            if p.exists():
                try:
                    loaded = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        data = loaded
                except Exception:
                    data = {}

            raw_args = data.get("clientArguments")
            args = [str(x) for x in raw_args] if isinstance(raw_args, list) else []
            if new_state:
                if CRED_ARG not in args:
                    args.append(CRED_ARG)
            else:
                args = [a for a in args if a != CRED_ARG]

            data["clientArguments"] = args
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

        return new_state

    def active_status(self):
        if not self.active_creds_path.exists():
            return False, None
        return True, self.try_read_display_name(self.active_creds_path)

    @staticmethod
    def try_read_display_name(path: Path):
        try:
            for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.lstrip()
                if not line or line.startswith("#") or line.startswith("!"):
                    continue
                if not line.lower().startswith("jx_display_name"):
                    continue
                rest = line[len("jx_display_name"):].lstrip(" \t")
                if rest.startswith(("=", ":")):
                    rest = rest[1:].lstrip(" \t")
                return AccountManagerBackend._unescape_java_prop(rest).strip() or None
        except Exception:
            pass
        return None

    @staticmethod
    def _unescape_java_prop(val: str) -> str:
        out = []
        i = 0
        n = len(val)
        while i < n:
            ch = val[i]
            if ch == "\\" and i + 1 < n:
                i += 1
                nxt = val[i]
                if nxt == "u" and i + 4 < n:
                    hex_part = val[i + 1 : i + 5]
                    if re.fullmatch(r"[0-9a-fA-F]{4}", hex_part):
                        code = int(hex_part, 16)
                        out.append(" " if code == 0x00A0 else chr(code))
                        i += 5
                        continue
                mapping = {"t": "\t", "n": "\n", "r": "\r"}
                out.append(mapping.get(nxt, nxt))
            else:
                out.append(ch)
            i += 1
        return "".join(out)

    @staticmethod
    def sanitize_name(name: str) -> str:
        cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip().rstrip(".")
        return cleaned

    def list_characters(self):
        self._ensure_vault_dir()
        names = [p.stem for p in self.vault_dir.glob("*.properties") if p.is_file()]
        return sorted(names, key=lambda s: s.lower())

    def save_current(self, name: str, overwrite: bool = False):
        if not self.active_creds_path.exists():
            raise FileNotFoundError(
                "No credentials.properties found in ~/.runelite.\n"
                "Turn Capture Mode ON and launch your character via Jagex Launcher first."
            )
        safe = self.sanitize_name(name)
        if not safe:
            raise ValueError("Please enter a valid character name.")

        self._ensure_vault_dir()
        dest = self.vault_dir / f"{safe}.properties"
        if dest.exists() and not overwrite:
            return False, safe

        shutil.copy2(self.active_creds_path, dest)
        self._secure_file(dest)
        return True, safe

    def remove_active(self):
        if self.active_creds_path.exists():
            self.active_creds_path.unlink()

    def delete_character(self, name: str):
        safe = self.sanitize_name(name)
        target = self.vault_dir / f"{safe}.properties"
        if target.exists():
            target.unlink()

    def get_saved_launcher_path(self):
        if self.custom_exe_config.exists():
            saved = self.custom_exe_config.read_text(encoding="utf-8", errors="replace").strip().strip('"')
            if saved:
                return saved
        return None

    def set_saved_launcher_path(self, path_str: str):
        self._ensure_vault_dir()
        self.custom_exe_config.write_text(path_str.strip(), encoding="utf-8")

    def find_runelite_command(self):
        saved = self.get_saved_launcher_path()
        if saved:
            if saved == "flatpak:net.runelite.RuneLite":
                return ["flatpak", "run", "net.runelite.RuneLite"]
            p = Path(saved).expanduser()
            if p.exists():
                return self._build_launch_cmd(p)

        if SYSTEM == "Darwin":
            for app in [Path("/Applications/RuneLite.app"), self.home / "Applications" / "RuneLite.app"]:
                if app.exists():
                    return ["open", "-n", "-a", str(app)]
            return None

        if SYSTEM == "Windows":
            local_app_data = Path(os.environ.get("LOCALAPPDATA", self.home / "AppData" / "Local"))
            candidates = [
                local_app_data / "RuneLite" / "RuneLite.exe",
                local_app_data / "Programs" / "RuneLite" / "RuneLite.exe",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "RuneLite" / "RuneLite.exe",
                Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "RuneLite" / "RuneLite.exe",
            ]
            for c in candidates:
                if c.is_file():
                    return [str(c)]
            return None

        # Linux candidates
        appimage_candidates = [
            self.home / "Applications" / "RuneLite.AppImage",
            self.home / "RuneLite.AppImage",
            self.home / "Downloads" / "RuneLite.AppImage",
            self.home / "Desktop" / "RuneLite.AppImage",
            self.home / ".local" / "bin" / "RuneLite.AppImage",
            self.home / ".local" / "bin" / "runelite",
            Path("/opt/runelite/RuneLite.AppImage"),
        ]
        for c in appimage_candidates:
            if c.is_file():
                return self._build_launch_cmd(c)

        for bin_name in ("runelite", "RuneLite.AppImage", "RuneLite"):
            found = shutil.which(bin_name)
            if found:
                return [found]

        if shutil.which("flatpak"):
            try:
                res = subprocess.run(
                    ["flatpak", "info", "net.runelite.RuneLite"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if res.returncode == 0:
                    return ["flatpak", "run", "net.runelite.RuneLite"]
            except Exception:
                pass

        return None

    def _build_launch_cmd(self, path: Path):
        if SYSTEM == "Darwin" and path.suffix.lower() == ".app":
            return ["open", "-n", "-a", str(path)]
        if SYSTEM != "Windows" and path.is_file() and not os.access(path, os.X_OK):
            try:
                path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass
        return [str(path)]

    def launch_character(self, name: str):
        safe = self.sanitize_name(name)
        saved_file = self.vault_dir / f"{safe}.properties"
        if not saved_file.is_file():
            raise FileNotFoundError(f'Saved file for "{safe}" was not found.')

        cmd = self.find_runelite_command()
        if not cmd:
            raise LookupError("RUNELITE_NOT_FOUND")

        self.rl_data_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(saved_file, self.active_creds_path)
        self._secure_file(self.active_creds_path)

        kwargs = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if SYSTEM == "Windows":
            kwargs["cwd"] = str(Path(cmd[0]).parent)
        else:
            kwargs["start_new_session"] = True

        subprocess.Popen(cmd, **kwargs)

    def open_vault_folder(self):
        self._ensure_vault_dir()
        if SYSTEM == "Darwin":
            subprocess.Popen(["open", str(self.vault_dir)])
        elif SYSTEM == "Windows":
            os.startfile(str(self.vault_dir))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(self.vault_dir)])


# ---------------------------------------------------------------------------
# Desktop Tkinter GUI
# ---------------------------------------------------------------------------
def run_tk_gui(backend: AccountManagerBackend):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    BG_DARK = "#1C1E24"
    CARD_DARK = "#272A33"
    INPUT_DARK = "#181A1F"
    TEXT_PRIMARY = "#F0F2F6"
    TEXT_MUTED = "#9CA3AF"
    GREEN = "#16A34A"
    RED = "#DC2626"
    DARK_RED = "#7F1D1D"
    GOLD = "#EAB308"

    root = tk.Tk()
    root.title("RuneLite Account Manager")
    root.geometry("465x415")
    root.resizable(False, False)
    root.configure(bg=BG_DARK)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(
        "Dark.TCombobox",
        fieldbackground=INPUT_DARK,
        background=CARD_DARK,
        foreground=TEXT_PRIMARY,
        arrowcolor=TEXT_PRIMARY,
        bordercolor=CARD_DARK,
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", INPUT_DARK)],
        foreground=[("readonly", TEXT_PRIMARY)],
        selectbackground=[("readonly", INPUT_DARK)],
        selectforeground=[("readonly", TEXT_PRIMARY)],
    )

    state = {"last_auto_name": "", "last_mtime": None}

    # Header
    tk.Label(
        root, text="RuneLite Account Manager", bg=BG_DARK, fg=GOLD, font=("Segoe UI", 14, "bold")
    ).place(x=18, y=12)
    tk.Label(
        root,
        text="Save, switch, and launch multiple RuneLite characters",
        bg=BG_DARK,
        fg=TEXT_MUTED,
        font=("Segoe UI", 9),
    ).place(x=18, y=40)

    # Card 1: Capture Toggle
    card1 = tk.Frame(root, bg=CARD_DARK, width=429, height=56)
    card1.place(x=18, y=68)
    tk.Label(
        card1,
        text="Capture Credentials Mode\n(--insecure-write-credentials)",
        bg=CARD_DARK,
        fg=TEXT_PRIMARY,
        justify="left",
        font=("Segoe UI", 9),
    ).place(x=12, y=9)

    btn_toggle = tk.Button(
        card1,
        text="OFF",
        bg=RED,
        fg="white",
        activebackground=RED,
        activeforeground="white",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
    )
    btn_toggle.place(x=316, y=12, width=100, height=32)

    # Card 2: Active Credentials
    card2 = tk.Frame(root, bg=CARD_DARK, width=429, height=104)
    card2.place(x=18, y=136)
    tk.Label(
        card2,
        text="ACTIVE CREDENTIALS (~/.runelite/credentials.properties)",
        bg=CARD_DARK,
        fg=TEXT_MUTED,
        font=("Segoe UI", 8, "bold"),
    ).place(x=12, y=8)

    lbl_active = tk.Label(card2, text="Checking...", bg=CARD_DARK, fg=TEXT_PRIMARY, font=("Segoe UI", 9))
    lbl_active.place(x=12, y=30)

    btn_refresh = tk.Button(
        card2,
        text="Refresh",
        bg="#3A3E4A",
        fg=TEXT_PRIMARY,
        activebackground="#4B5563",
        activeforeground="white",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 8),
        cursor="hand2",
    )
    btn_refresh.place(x=345, y=27, width=72, height=24)

    char_name_var = tk.StringVar()
    entry_name = tk.Entry(
        card2,
        textvariable=char_name_var,
        bg=INPUT_DARK,
        fg=TEXT_PRIMARY,
        insertbackground=TEXT_PRIMARY,
        relief="flat",
        highlightthickness=1,
        highlightbackground="#3F4452",
        highlightcolor=GOLD,
        font=("Segoe UI", 10),
    )
    entry_name.place(x=12, y=62, width=196, height=28)

    btn_save = tk.Button(
        card2,
        text="Save Copy",
        bg=GREEN,
        fg="white",
        activebackground="#15803D",
        activeforeground="white",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 9, "bold"),
        cursor="hand2",
    )
    btn_save.place(x=216, y=62, width=94, height=28)

    btn_remove = tk.Button(
        card2,
        text="Remove File",
        bg=DARK_RED,
        fg="white",
        activebackground=RED,
        activeforeground="white",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 9),
        cursor="hand2",
    )
    btn_remove.place(x=318, y=62, width=99, height=28)

    # Card 3: Saved Characters
    card3 = tk.Frame(root, bg=CARD_DARK, width=429, height=114)
    card3.place(x=18, y=252)
    tk.Label(card3, text="SAVED CHARACTERS", bg=CARD_DARK, fg=TEXT_MUTED, font=("Segoe UI", 8, "bold")).place(
        x=12, y=8
    )

    selected_char_var = tk.StringVar()
    cmb_chars = ttk.Combobox(
        card3, textvariable=selected_char_var, state="readonly", style="Dark.TCombobox", font=("Segoe UI", 10)
    )
    cmb_chars.place(x=12, y=32, width=310, height=28)

    btn_delete = tk.Button(
        card3,
        text="Delete",
        bg=RED,
        fg="white",
        activebackground="#B91C1C",
        activeforeground="white",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 9, "bold"),
        cursor="hand2",
    )
    btn_delete.place(x=330, y=32, width=87, height=28)

    btn_launch = tk.Button(
        card3,
        text="Launch Selected Character",
        bg=GOLD,
        fg="#141418",
        activebackground="#CA8A04",
        activeforeground="#141418",
        bd=0,
        highlightthickness=0,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
    )
    btn_launch.place(x=12, y=70, width=405, height=33)

    # Footer
    lbl_status = tk.Label(root, text="Ready.", bg=BG_DARK, fg=TEXT_MUTED, anchor="w", font=("Segoe UI", 8))
    lbl_status.place(x=18, y=380, width=330, height=20)

    lbl_folder = tk.Label(
        root, text="Saved Folder", bg=BG_DARK, fg=GOLD, cursor="hand2", font=("Segoe UI", 8, "underline")
    )
    lbl_folder.place(x=362, y=380)
    lbl_folder.bind("<Button-1>", lambda e: backend.open_vault_folder())

    def set_status(msg: str):
        lbl_status.configure(text=msg)

    def refresh_capture_btn():
        is_on = backend.is_capture_on()
        btn_toggle.configure(
            text="ON" if is_on else "OFF",
            bg=GREEN if is_on else RED,
            activebackground=GREEN if is_on else RED,
        )

    def refresh_active():
        exists, detected = backend.active_status()
        if exists:
            if detected:
                lbl_active.configure(text=f"Active file found: {detected}", fg="#4ADE80")
                cur = char_name_var.get().strip()
                if not cur or cur == state["last_auto_name"]:
                    char_name_var.set(detected)
                    state["last_auto_name"] = detected
            else:
                lbl_active.configure(text="Active file found (enter a name below)", fg="#4ADE80")
            btn_save.configure(state="normal")
            btn_remove.configure(state="normal")
        else:
            lbl_active.configure(text="No active credentials.properties in ~/.runelite", fg=TEXT_MUTED)
            if char_name_var.get().strip() == state["last_auto_name"]:
                char_name_var.set("")
                state["last_auto_name"] = ""
            btn_save.configure(state="disabled")
            btn_remove.configure(state="disabled")

    def refresh_chars(select_name=None):
        prev = select_name or selected_char_var.get()
        chars = backend.list_characters()
        cmb_chars["values"] = chars
        if chars:
            selected_char_var.set(prev if prev in chars else chars[0])
            btn_launch.configure(state="normal")
            btn_delete.configure(state="normal")
        else:
            selected_char_var.set("")
            btn_launch.configure(state="disabled")
            btn_delete.configure(state="disabled")

    def refresh_all():
        refresh_capture_btn()
        refresh_active()
        refresh_chars()

    def on_toggle():
        try:
            is_on = backend.toggle_capture()
            refresh_capture_btn()
            set_status(
                "Capture mode ON (launch via Jagex Launcher to generate file)." if is_on else "Capture mode OFF."
            )
        except Exception as exc:
            messagebox.showerror("Error", f"Failed to update settings.json:\n{exc}")

    def on_save():
        name = char_name_var.get().strip()
        if not name:
            messagebox.showwarning("Name Required", "Please enter a character name first.")
            entry_name.focus_set()
            return
        try:
            saved, safe = backend.save_current(name, overwrite=False)
            if not saved:
                if not messagebox.askyesno(
                    "Overwrite Character?",
                    f'A saved character named "{safe}" already exists.\nOverwrite it with the current credentials?',
                ):
                    return
                _, safe = backend.save_current(name, overwrite=True)
            char_name_var.set("")
            state["last_auto_name"] = ""
            refresh_chars(safe)
            set_status(f'Saved "{safe}"!')
        except Exception as exc:
            messagebox.showerror("Save Error", str(exc))
            refresh_active()

    def on_remove_active():
        if not messagebox.askyesno(
            "Remove Active Credentials",
            "Delete the active credentials.properties file from ~/.runelite?\n(Your saved copies will NOT be affected.)",
        ):
            return
        try:
            backend.remove_active()
            char_name_var.set("")
            state["last_auto_name"] = ""
            refresh_active()
            set_status("Removed active credentials.properties.")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def on_delete_char():
        sel = selected_char_var.get()
        if not sel:
            return
        if not messagebox.askyesno("Delete Character", f'Delete saved character "{sel}"?'):
            return
        try:
            backend.delete_character(sel)
            refresh_chars()
            set_status(f'Deleted "{sel}".')
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def on_launch():
        sel = selected_char_var.get()
        if not sel:
            return
        try:
            backend.launch_character(sel)
            refresh_active()
            set_status(f'Loaded "{sel}" and launched RuneLite.')
        except LookupError:
            title = "Locate RuneLite.app" if SYSTEM == "Darwin" else "Locate RuneLite (AppImage or binary)"
            chosen = (
                filedialog.askdirectory(title=title, mustexist=True)
                if SYSTEM == "Darwin"
                else filedialog.askopenfilename(title=title)
            )
            if not chosen:
                return
            backend.set_saved_launcher_path(chosen)
            try:
                backend.launch_character(sel)
                refresh_active()
                set_status(f'Loaded "{sel}" and launched RuneLite.')
            except Exception as exc2:
                messagebox.showerror("Launch Error", str(exc2))
        except Exception as exc:
            messagebox.showerror("Launch Error", str(exc))

    btn_toggle.configure(command=on_toggle)
    btn_refresh.configure(command=lambda: (refresh_all(), set_status("Refreshed.")))
    btn_save.configure(command=on_save)
    btn_remove.configure(command=on_remove_active)
    btn_delete.configure(command=on_delete_char)
    btn_launch.configure(command=on_launch)

    def poll_active_file():
        try:
            if backend.focus_signal_path.exists():
                try:
                    backend.focus_signal_path.unlink()
                except OSError:
                    pass
                root.deiconify()
                root.lift()
                root.attributes("-topmost", True)
                root.after(120, lambda: root.attributes("-topmost", False))
                root.focus_force()

            mtime = backend.active_creds_path.stat().st_mtime if backend.active_creds_path.exists() else None
            if mtime != state["last_mtime"]:
                state["last_mtime"] = mtime
                refresh_active()
        except Exception:
            pass
        root.after(800, poll_active_file)

    refresh_all()
    poll_active_file()
    root.mainloop()


# ---------------------------------------------------------------------------
# Localhost Browser UI Fallback (when python3-tk is not installed)
# ---------------------------------------------------------------------------
WEB_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>RuneLite Account Manager</title>
<style>
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { background: #1C1E24; color: #F0F2F6; margin: 0; display: flex; justify-content: center; padding: 32px 16px; }
  .app { width: 460px; }
  h1 { color: #EAB308; font-size: 22px; margin: 0 0 4px; }
  .sub { color: #9CA3AF; font-size: 13px; margin-bottom: 18px; }
  .card { background: #272A33; border-radius: 8px; padding: 14px 16px; margin-bottom: 14px; }
  .card-title { color: #9CA3AF; font-size: 11px; font-weight: 700; letter-spacing: 0.4px; margin-bottom: 8px; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  input, select { background: #181A1F; color: #F0F2F6; border: 1px solid #3F4452; border-radius: 5px; padding: 7px 10px; font-size: 14px; flex: 1; }
  button { border: none; border-radius: 5px; padding: 8px 14px; font-size: 13px; font-weight: 700; cursor: pointer; color: #fff; }
  button:disabled { opacity: 0.45; cursor: not-allowed; }
  .btn-on { background: #16A34A; min-width: 96px; }
  .btn-off { background: #DC2626; min-width: 96px; }
  .btn-green { background: #16A34A; }
  .btn-darkred { background: #7F1D1D; }
  .btn-red { background: #DC2626; }
  .btn-gold { background: #EAB308; color: #141418; width: 100%; margin-top: 10px; padding: 10px; font-size: 14px; }
  .status-active { font-size: 13px; margin-bottom: 10px; color: #9CA3AF; }
  .status-active.found { color: #4ADE80; }
  .footer { display: flex; justify-content: space-between; font-size: 12px; color: #9CA3AF; margin-top: 6px; }
  .footer a { color: #EAB308; text-decoration: underline; cursor: pointer; }
</style>
</head>
<body>
<div class="app">
  <h1>RuneLite Account Manager</h1>
  <div class="sub">Save, switch, and launch multiple RuneLite characters</div>

  <div class="card row">
    <div style="font-size:13px;line-height:1.4">Capture Credentials Mode<br><span style="color:#9CA3AF">--insecure-write-credentials</span></div>
    <button id="btnToggle" class="btn-off" onclick="api('toggle')">OFF</button>
  </div>

  <div class="card">
    <div class="card-title">ACTIVE CREDENTIALS (~/.runelite/credentials.properties)</div>
    <div id="activeLabel" class="status-active">Checking...</div>
    <div class="row">
      <input id="charName" placeholder="Character name" />
      <button id="btnSave" class="btn-green" onclick="saveChar()">Save Copy</button>
      <button id="btnRemove" class="btn-darkred" onclick="removeActive()">Remove File</button>
    </div>
  </div>

  <div class="card">
    <div class="card-title">SAVED CHARACTERS</div>
    <div class="row">
      <select id="charSelect"></select>
      <button id="btnDelete" class="btn-red" onclick="deleteChar()">Delete</button>
    </div>
    <button id="btnLaunch" class="btn-gold" onclick="launchChar()">Launch Selected Character</button>
  </div>

  <div class="footer">
    <span id="statusMsg">Ready.</span>
    <a onclick="api('open_folder')">Saved Folder</a>
  </div>
</div>
<script>
const TOKEN = "__TOKEN__";
let lastAuto = "";
async function api(action, body={}) {
  const res = await fetch("/api/" + action, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-Token": TOKEN},
    body: JSON.stringify(body)
  });
  return await res.json();
}
async function refreshState() {
  const s = await api("state");
  const t = document.getElementById("btnToggle");
  t.textContent = s.capture_on ? "ON" : "OFF";
  t.className = s.capture_on ? "btn-on" : "btn-off";
  const lbl = document.getElementById("activeLabel");
  const inp = document.getElementById("charName");
  if (s.active_exists) {
    lbl.textContent = s.detected ? ("Active file found: " + s.detected) : "Active file found (enter a name below)";
    lbl.className = "status-active found";
    if (s.detected && (!inp.value.trim() || inp.value.trim() === lastAuto)) {
      inp.value = s.detected;
      lastAuto = s.detected;
    }
  } else {
    lbl.textContent = "No active credentials.properties in ~/.runelite";
    lbl.className = "status-active";
    if (inp.value.trim() === lastAuto) { inp.value = ""; lastAuto = ""; }
  }
  document.getElementById("btnSave").disabled = !s.active_exists;
  document.getElementById("btnRemove").disabled = !s.active_exists;

  const sel = document.getElementById("charSelect");
  const prev = sel.value;
  sel.innerHTML = "";
  for (const c of s.characters) {
    const opt = document.createElement("option");
    opt.value = c; opt.textContent = c;
    sel.appendChild(opt);
  }
  if (s.characters.includes(prev)) sel.value = prev;
  document.getElementById("btnLaunch").disabled = s.characters.length === 0;
  document.getElementById("btnDelete").disabled = s.characters.length === 0;
}
function setMsg(m) { document.getElementById("statusMsg").textContent = m; }
async function saveChar(overwrite=false) {
  const name = document.getElementById("charName").value.trim();
  if (!name) { alert("Please enter a character name."); return; }
  const r = await api("save", {name, overwrite});
  if (r.needs_confirm) {
    if (confirm('Overwrite saved character "' + r.safe_name + '"?')) return saveChar(true);
    return;
  }
  if (r.error) { alert(r.error); return; }
  document.getElementById("charName").value = ""; lastAuto = "";
  await refreshState();
  document.getElementById("charSelect").value = r.safe_name;
  setMsg('Saved "' + r.safe_name + '"!');
}
async function removeActive() {
  if (!confirm("Delete active credentials.properties from ~/.runelite? (Saved copies are kept.)")) return;
  const r = await api("remove_active");
  if (r.error) alert(r.error);
  await refreshState();
  setMsg("Removed active credentials.properties.");
}
async function deleteChar() {
  const name = document.getElementById("charSelect").value;
  if (!name || !confirm('Delete saved character "' + name + '"?')) return;
  await api("delete", {name});
  await refreshState();
  setMsg('Deleted "' + name + '".');
}
async function launchChar() {
  const name = document.getElementById("charSelect").value;
  if (!name) return;
  let r = await api("launch", {name});
  if (r.need_path) {
    const p = prompt("Enter full path to RuneLite.app or RuneLite.AppImage:");
    if (!p) return;
    r = await api("launch", {name, custom_path: p});
  }
  if (r.error) { alert(r.error); return; }
  await refreshState();
  setMsg('Loaded "' + name + '" and launched RuneLite.');
}
refreshState();
setInterval(refreshState, 2000);
</script>
</body>
</html>
"""


def run_web_fallback(backend: AccountManagerBackend):
    token = secrets.token_hex(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def _send_json(self, obj, code=200):
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if urllib.parse.urlparse(self.path).path != "/":
                self.send_error(404)
                return
            html = WEB_HTML.replace("__TOKEN__", token).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

        def do_POST(self):
            if self.headers.get("X-Token") != token:
                self._send_json({"error": "Forbidden"}, 403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            action = self.path.split("/api/", 1)[-1]
            try:
                if action == "state":
                    exists, detected = backend.active_status()
                    self._send_json(
                        {
                            "capture_on": backend.is_capture_on(),
                            "active_exists": exists,
                            "detected": detected,
                            "characters": backend.list_characters(),
                        }
                    )
                elif action == "toggle":
                    self._send_json({"capture_on": backend.toggle_capture()})
                elif action == "save":
                    saved, safe = backend.save_current(body.get("name", ""), bool(body.get("overwrite")))
                    if not saved:
                        self._send_json({"needs_confirm": True, "safe_name": safe})
                    else:
                        self._send_json({"ok": True, "safe_name": safe})
                elif action == "remove_active":
                    backend.remove_active()
                    self._send_json({"ok": True})
                elif action == "delete":
                    backend.delete_character(body.get("name", ""))
                    self._send_json({"ok": True})
                elif action == "launch":
                    if body.get("custom_path"):
                        backend.set_saved_launcher_path(body["custom_path"])
                    try:
                        backend.launch_character(body.get("name", ""))
                        self._send_json({"ok": True})
                    except LookupError:
                        self._send_json({"need_path": True})
                elif action == "open_folder":
                    backend.open_vault_folder()
                    self._send_json({"ok": True})
                else:
                    self._send_json({"error": "Unknown action"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)})

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    try:
        backend.web_url_path.write_text(url, encoding="utf-8")
    except Exception:
        pass
    print(f"RuneLite Account Manager running at {url} (Press Ctrl+C to stop)")
    threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            backend.web_url_path.unlink(missing_ok=True)
        except Exception:
            pass


def main():
    backend = AccountManagerBackend()
    if not backend.acquire_single_instance():
        if backend.web_url_path.exists():
            try:
                existing_url = backend.web_url_path.read_text(encoding="utf-8").strip()
                if existing_url.startswith("http://127.0.0.1:"):
                    webbrowser.open(existing_url)
            except Exception:
                pass
        return

    if "--web" not in sys.argv:
        try:
            import tkinter  # noqa: F401

            try:
                backend.web_url_path.unlink(missing_ok=True)
            except Exception:
                pass
            run_tk_gui(backend)
            return
        except Exception as exc:
            print(f"Tkinter GUI unavailable ({exc}); starting localhost browser UI fallback...")
    run_web_fallback(backend)


if __name__ == "__main__":
    main()
