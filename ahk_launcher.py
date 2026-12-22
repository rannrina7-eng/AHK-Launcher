"""
AHK Launcher (Web UI 版)
- 見た目は web フォルダの HTML / CSS / JS(Modrinth 風)。
- この Python ファイルは「裏方」:マクロの起動・停止、ファイルの読み書き、フォルダの見張りをします。
- 画面は pywebview(Windows の Edge WebView2)で表示します。
"""
import base64
import glob
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
import uuid
from pathlib import Path

import ai_client
import hotkey
import pack
import schedule
import updater
import winint

APP_NAME = "AHK Launcher"
APP_VERSION = "0.8.0"
DEFAULT_UPDATE_REPO = "rannrina7-eng/AHK-Launcher"   # 新しい版をくばっている場所(GitHub)
BG = "#16181c"
MUTEX_NAME = "AHKLauncher_Running"      # installer.iss の AppMutex と同じ名前にする
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{6B0F1C52-7C1E-4E0B-9A55-3D1C2F7A9E41}_is1"   # installer.iss の AppId + _is1
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AHKLauncher"
DATA_FILE = DATA_DIR / "data.json"
DEFAULT_MACRO_DIR = DATA_DIR / "Macros"
BACKUP_DIR = DATA_DIR / "Backups"
ICON_DIR = DATA_DIR / "Icons"                     # 読みこんだマクロのアイコン
AHK_SITE = "https://www.autohotkey.com/"          # AutoHotkey の公式ページ
UPDATE_OK = DATA_DIR / "update_ok.txt"            # 画面が出たら書く(入れかえバッチが「起動できた」と知るため)
UPDATE_BACK = DATA_DIR / "update_rollback.txt"    # 前の版にもどしたとき、だめだった版の番号が入る
MAX_BACKUPS = 20
BACKUP_NAME = re.compile(r"^\d{8}-\d{6}-\d{6}\.ahk$")
DEFAULT_STOP_KEY = "Ctrl+Alt+F12"
SORTS = ("name", "added", "recent", "fav")

TEMPLATES = {
    "v2": (
        "#Requires AutoHotkey v2.0\n"
        "#SingleInstance Force\n"
        "\n"
        "; ここにマクロを書いていきます。\n"
        "; ↓ 例:F1 キーをおすと、メッセージが出ます。(いらなければ消してね)\n"
        "F1::MsgBox(\"こんにちは!\")\n"
    ),
    "v1": (
        "#NoEnv\n"
        "#SingleInstance Force\n"
        "SendMode Input\n"
        "\n"
        "; ここにマクロを書いていきます。\n"
        "; ↓ 例:F1 キーをおすと、メッセージが出ます。(いらなければ消してね)\n"
        "F1::MsgBox, こんにちは!\n"
    ),
}


# ---------------------------------------------------------------- 小さな道具
def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def is_inside(path, folder):
    try:
        f = norm(folder)
        return os.path.commonpath([norm(path), f]) == f
    except ValueError:
        return False


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip().rstrip(".")


def load_data():
    data = {
        "settings": {"v1": "", "v2": "", "default_version": "v1", "macro_dir": "",
                     "font": "", "performance": False, "new_version": "v2",
                     "theme": "dark", "accent": "green",
                     "update_repo": DEFAULT_UPDATE_REPO, "stop_hotkey": DEFAULT_STOP_KEY, "sort": "name", "ai_model": "", "ai_key": "", "ai_provider": "claude", "ai_keys": {}, "ai_models": {},
                     "tray": True, "autostart": False, "tray_told": False},
        "macros": [],
    }
    try:
        if DATA_FILE.exists():
            loaded = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            data["settings"].update(loaded.get("settings", {}))
            data["macros"] = loaded.get("macros", [])
            if not data["settings"].get("update_repo"):      # 前の版が「空っぽ」を保存していても、初めの場所を使う
                data["settings"]["update_repo"] = DEFAULT_UPDATE_REPO
    except Exception:
        pass
    return data


_save_lock = threading.Lock()


def save_data(data):
    """べつのファイルに書いてから入れかえる(書いている途中で終わっても、前の設定がこわれないように)"""
    with _save_lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        text = json.dumps(data, ensure_ascii=False, indent=2)
        tmp = DATA_FILE.with_suffix(".tmp")
        try:
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, DATA_FILE)
        except OSError:
            DATA_FILE.write_text(text, encoding="utf-8")


def find_ahk():
    """PCに入っているAutoHotkeyを探す。{'v1': [...], 'v2': [...]}"""
    bases = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
    ]
    v1, v2 = [], []
    for base in bases:
        root = os.path.join(base, "AutoHotkey")
        for name in ("AutoHotkey64.exe", "AutoHotkey32.exe", "AutoHotkey.exe"):
            v2 += glob.glob(os.path.join(root, "v2", name))
        for name in ("AutoHotkeyU64.exe", "AutoHotkeyU32.exe"):
            v1 += glob.glob(os.path.join(root, "v1.*", name))
            v1 += glob.glob(os.path.join(root, name))
        v1 += glob.glob(os.path.join(root, "AutoHotkey.exe"))
    return {"v1": sorted(set(v1), reverse=True), "v2": sorted(set(v2), reverse=True)}


def detect_version(path):
    """ファイルの中身から v1 / v2 を推理する。わからなければ None"""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")[:6000]
    except Exception:
        return None
    m = re.search(r"#Requires\s+AutoHotkey\s+v?(\d)", text, re.I)
    if m:
        return "v" + m.group(1) if m.group(1) in ("1", "2") else None
    v1_hints = r"#NoEnv|^\s*SendMode,?\s+Input|^\s*MsgBox,|^\s*Sleep,\s*\d|%\w+%"
    if re.search(v1_hints, text, re.I | re.M):
        return "v1"
    return None


def _dialog_const(name):
    import webview
    fd = getattr(webview, "FileDialog", None)
    if fd is not None and hasattr(fd, name):
        return getattr(fd, name)
    return {"OPEN": webview.OPEN_DIALOG, "FOLDER": webview.FOLDER_DIALOG, "SAVE": webview.SAVE_DIALOG}[name]


# ---------------------------------------------------------------- JS から呼ばれる窓口
class Api:
    """画面(JavaScript)から呼ばれる関数たち。
    ※ アンダースコア(_)で始まるものは、画面からは見えません。"""

    def __init__(self):
        self._data = load_data()
        self._procs = {}            # id -> Popen
        self._outs = {}             # id -> (出力のかけら, 読み取りスレッド)
        self._errors = {}           # id -> 直前に出たエラーの文章
        self._lock = threading.RLock()      # 画面・キー・時計から、同時にマクロをさわらないように
        self._hk = hotkey.Listener(lambda: self._stop_all())
        self._keys = hotkey.MultiListener(self._toggle)
        self._keys_now = {}                 # いま登録してある起動キー
        self._bg = False                    # 起動キーと時計が動いているか
        self._tray = None
        self._quitting = False
        self._ahk_seen = (0, {})            # (調べた時刻, 結果)
        self._pending_import = []
        self._window = None
        self._dirty = False         # コードの画面に、保存していない変更があるか
        self._ver_cache = {}
        self._icon_cache = {}
        self._update = {"state": "none", "available": False, "version": "", "verified": False,
                        "progress": 0, "error": "", "asset_url": "", "page_url": "", "sha256": "", "notes": ""}
        self._quit = self._exit_now
        self._read_rollback()
        self._sync_folder()

    # ---------- 内部の道具
    def _macro_dir(self):
        return Path(self._data["settings"].get("macro_dir") or DEFAULT_MACRO_DIR)

    def _in_dir(self, path):
        return is_inside(path, self._macro_dir())

    def _get(self, macro_id):
        return next((m for m in self._data["macros"] if m["id"] == macro_id), None)

    def _poll_procs(self):
        for i in [i for i, p in self._procs.items() if p.poll() is not None]:
            p = self._procs.pop(i)
            chunks, th = self._outs.pop(i, ([], None))
            if th:
                th.join(0.5)
            text = _decode_out(b"".join(chunks)).strip()
            if p.returncode not in (0, None) and text:
                self._errors[i] = text[-1500:]

    @staticmethod
    def _reader(proc, chunks):
        total = 0
        try:
            for line in iter(proc.stdout.readline, b""):
                if total < 20000:
                    chunks.append(line)
                    total += len(line)
        except Exception:
            pass

    def _stop(self, macro_id):
        self._outs.pop(macro_id, None)
        proc = self._procs.pop(macro_id, None)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    def _stop_all(self):
        with self._lock:
            for i in list(self._procs):
                self._stop(i)

    def _exit_now(self):
        if self._tray:
            self._tray.dispose()
            time.sleep(0.3)
        os._exit(0)

    # ---------- 起動キーと、自動スタート
    def _start_background(self):
        self._bg = True
        self._refresh_keys()
        threading.Thread(target=self._clock, daemon=True).start()

    def _clock(self):
        prev = datetime.now()
        while True:
            time.sleep(3)
            now = datetime.now()
            try:
                self._tick(prev, now)
            except Exception:
                pass
            prev = now

    def _tick(self, prev, now):
        self._refresh_keys()
        for m in list(self._data["macros"]):
            if not schedule.due(m.get("schedule"), prev, now):
                continue
            with self._lock:
                self._poll_procs()
                if m["id"] in self._procs:
                    continue
                r = self.start(m["id"])
            self._report(m, r, "時間になったので、動かしました")

    def _toggle(self, macro_id):
        """起動キーが押されたとき:動いていれば止める、止まっていれば動かす"""
        with self._lock:
            m = self._get(macro_id)
            if not m:
                return
            self._poll_procs()
            if macro_id in self._procs:
                self._stop(macro_id)
                return
            r = self.start(macro_id)
        self._report(m, r)

    def _report(self, m, r, ok_text=""):
        if not r["ok"]:
            self._errors[m["id"]] = r["error"]
        if self._tray and (ok_text or not r["ok"]):
            self._tray.notify(m["name"], ok_text if r["ok"] else r["error"], error=not r["ok"])

    def _refresh_keys(self):
        """マクロの起動キーが変わっていたら、登録しなおす"""
        if not self._bg:
            return
        with self._lock:
            want = {m["id"]: m["hotkey"] for m in self._data["macros"] if m.get("hotkey")}
            if want != self._keys_now:
                self._keys_now = want
                self._keys.set(want)

    def set_launch(self, macro_id, fields):
        """起動キーと自動スタートを決める"""
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        spec = str(fields.get("hotkey", "")).strip()
        if spec:
            p = hotkey.parse(spec)
            if not p:
                return {"ok": False, "error": "そのキーは使えません。\nCtrl / Alt / Shift / Win を1つ以上と、ほかのキーを組み合わせてね。(例: Ctrl+Alt+F1)"}
            if p == hotkey.parse(self._data["settings"].get("stop_hotkey", "")):
                return {"ok": False, "error": "そのキーは「ぜんぶ止める」で使っています。ちがうキーにしてね。"}
            other = next((x for x in self._data["macros"] if x is not m and hotkey.parse(x.get("hotkey", "")) == p), None)
            if other:
                return {"ok": False, "error": f"そのキーは「{other['name']}」で使っています。ちがうキーにしてね。"}
        sch = schedule.clean(fields.get("schedule"))
        if not sch:
            return {"ok": False, "error": "自動スタートの時刻と、曜日を1つ以上えらんでね。"}
        with self._lock:
            m["hotkey"] = hotkey.normalize(spec) if spec else ""
            m["schedule"] = sch
            save_data(self._data)
        self._refresh_keys()
        if spec and self._bg and not self._keys.ok.get(macro_id):
            return {"ok": True, "warn": "そのキーは、ほかのアプリが使っているようです。押しても動かないときは、ちがうキーにしてね。"}
        return {"ok": True}

    # ---------- AutoHotkey が入っているか
    def _ahk_ready(self, fresh=False):
        t, found = self._ahk_seen
        if fresh or not found or time.monotonic() - t > 5:
            found = {v: bool(self._resolve_exe(v)) for v in ("v1", "v2")}
            self._ahk_seen = (time.monotonic(), found)
        return found

    def recheck_ahk(self):
        return self._ahk_ready(fresh=True)

    def open_ahk_site(self):
        try:
            import webbrowser
            webbrowser.open(AHK_SITE)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------- 書き出しと読みこみ
    def _ask_file(self, save_name=""):
        types = ("AHKマクロ (*.zip)",) if save_name else ("マクロ (*.zip;*.ahk)", "すべてのファイル (*.*)")
        if save_name:
            res = self._window.create_file_dialog(_dialog_const("SAVE"), save_filename=save_name, file_types=types)
        else:
            res = self._window.create_file_dialog(_dialog_const("OPEN"), allow_multiple=False, file_types=types)
        if not res:
            return ""
        return res if isinstance(res, str) else str(res[0])

    def export_macros(self, ids):
        ms = [m for m in self._data["macros"] if m["id"] in set(ids or [])]
        if not ms:
            return {"ok": False, "error": "書き出すマクロを、えらんでね。"}
        base = safe_filename(ms[0]["name"]) if len(ms) == 1 else "AHKマクロ " + datetime.now().strftime("%Y-%m-%d")
        try:
            dest = self._ask_file((base or "AHKマクロ") + ".zip")
            if not dest:
                return {"ok": True, "canceled": True}
            if not dest.lower().endswith(".zip"):
                dest += ".zip"
            n, missing = pack.write(dest, ms, safe_filename)
        except Exception as e:
            return {"ok": False, "error": f"書き出せませんでした:\n{e}"}
        if not n:
            return {"ok": False, "error": "マクロのファイルが見つからないので、書き出せませんでした。"}
        return {"ok": True, "count": n, "missing": missing, "file": os.path.basename(dest)}

    def import_pick(self):
        """ファイルをえらんで、中身を見せる(まだ入れない)"""
        try:
            path = self._ask_file()
            if not path:
                return {"ok": True, "canceled": True}
            self._pending_import = pack.read(path)
        except pack.PackError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"読みこめませんでした:\n{e}"}
        return {"ok": True, "file": os.path.basename(path), "items": [
            {"name": it["name"], "version": it["version"], "group": it["group"],
             "text": self._decode(it["raw"])["text"][:100000], "cut": len(it["raw"]) > 100000}
            for it in self._pending_import]}

    def import_apply(self, indexes):
        """えらんだものだけ、置き場所のフォルダに入れる(動かしはしない)"""
        items, self._pending_import = self._pending_import, []
        chosen = [items[i] for i in sorted({i for i in (indexes or []) if type(i) is int}) if 0 <= i < len(items)]
        if not chosen:
            return {"ok": False, "error": "入れるマクロを、えらんでね。"}
        n = 0
        try:
            with self._lock:
                for it in chosen:
                    path, group = self._new_path(it["name"], it["group"])
                    path.write_bytes(it["raw"])
                    icon = ""
                    if it["icon_raw"]:
                        ICON_DIR.mkdir(parents=True, exist_ok=True)
                        icon = str(ICON_DIR / (uuid.uuid4().hex + it["icon_ext"]))
                        Path(icon).write_bytes(it["icon_raw"])
                    self._data["macros"].append({"id": uuid.uuid4().hex, "name": it["name"], "path": str(path),
                                                 "version": it["version"], "group": group, "icon": icon, "added": time.time()})
                    n += 1
                save_data(self._data)
        except Exception as e:
            save_data(self._data)
            return {"ok": False, "error": f"{n}個だけ入れたところで、止まりました:\n{e}"}
        return {"ok": True, "count": n}

    def _new_path(self, name, group):
        """置き場所の中の、まだ使っていないファイル名"""
        folder = self._macro_dir()
        gname = safe_filename(group)
        if gname:
            folder = folder / gname
        folder.mkdir(parents=True, exist_ok=True)
        base = safe_filename(name) or "新しいマクロ"
        path, n = folder / f"{base}.ahk", 2
        while path.exists():
            path = folder / f"{base} ({n}).ahk"
            n += 1
        return path, group if gname else ""

    # ---------- 裏で動く(タスクトレイ)
    def _apply_tray(self):
        want = bool(self._data["settings"].get("tray", True))
        if want and not self._tray:
            try:
                self._tray = winint.Tray(self._window.native, APP_NAME, resource_path("app.ico"),
                                         self._show_window, self._stop_all, self._quit_app)
            except Exception:
                self._tray = None               # 作れないときは、× でふつうに閉じる
        elif not want and self._tray:
            self._tray.dispose()
            self._tray = None

    def _on_shown(self, start_hidden=False):
        self._apply_tray()
        if start_hidden and not self._tray:
            self._show_window()

    def _show_window(self):
        winint.bring_to_front(self._window.native)

    def _quit_app(self):
        """トレイの「終了」"""
        if self._dirty:
            self._show_window()
        if not self._confirm_close():
            return
        self._quitting = True
        self._window.destroy()

    def _on_closed(self):
        if self._tray:
            self._tray.dispose()

    def _resolved_version(self, m):
        try:
            key = (m["path"], os.path.getmtime(m["path"]))
        except OSError:
            return None
        if key not in self._ver_cache:
            self._ver_cache[key] = detect_version(m["path"])
        return self._ver_cache[key]

    def _resolve_exe(self, ver):
        p = self._data["settings"].get(ver, "")
        if p and os.path.exists(p):
            return p
        found = find_ahk()[ver]
        return found[0] if found else None

    def _sync_folder(self):
        """置き場所のフォルダを見て、ライブラリを合わせる"""
        folder = self._macro_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except Exception:
            return False
        changed = False
        keep = []
        for m in self._data["macros"]:
            if self._in_dir(m["path"]) and not os.path.exists(m["path"]):
                self._stop(m["id"])
                changed = True
            else:
                keep.append(m)
        self._data["macros"] = keep

        known = {norm(m["path"]) for m in self._data["macros"]}
        for p in sorted(folder.rglob("*.ahk")):
            if norm(p) in known:
                continue
            rel = p.relative_to(folder)
            self._data["macros"].append({
                "id": uuid.uuid4().hex, "name": p.stem, "path": str(p), "version": "auto",
                "group": rel.parts[0] if len(rel.parts) > 1 else "", "icon": "", "added": time.time(),
            })
            changed = True
        if changed:
            save_data(self._data)
        return changed

    def _change_macro_dir(self, new_dir):
        old = self._macro_dir()
        keep = []
        for m in self._data["macros"]:
            if is_inside(m["path"], old):
                self._stop(m["id"])
            else:
                keep.append(m)
        self._data["macros"] = keep
        self._data["settings"]["macro_dir"] = new_dir
        self._sync_folder()

    def _on_closing(self):
        """ウィンドウを閉じるとき(False を返すと、閉じるのをやめる)"""
        if self._quitting:
            return True
        if self._tray:                          # かくれるだけ。書きかけのコードも、そのまま残る
            self._window.native.Hide()
            st = self._data["settings"]
            if not st.get("tray_told"):
                st["tray_told"] = True
                save_data(self._data)
                self._tray.notify("裏で動いています", "画面右下のアイコンから、ひらく・終了ができます。(設定の「動作」で変えられます)")
            return False
        return self._confirm_close()

    def _confirm_close(self):
        try:
            w = self._window
            if self._dirty and not w.create_confirmation_dialog(
                    APP_NAME, "保存していない変更があります。\nこのまま閉じますか?"):
                return False
            self._poll_procs()
            if self._procs and w.create_confirmation_dialog(
                    APP_NAME, "実行中のマクロも止めますか?\n(「いいえ」だと動いたまま閉じます)"):
                self._stop_all()
        except Exception:
            pass
        return True

    # ---------- 画面から呼ばれる関数
    def get_state(self):
        """いまの全部の状態。画面が1秒ごとに呼ぶ(フォルダの見張りもここでやる)"""
        with self._lock:
            return self._state()

    def _state(self):
        self._poll_procs()
        self._sync_folder()
        macros = []
        for m in self._data["macros"]:
            macros.append({
                "id": m["id"], "name": m["name"], "path": m["path"], "filename": os.path.basename(m["path"]),
                "version": m.get("version", "auto"), "resolved": self._resolved_version(m),
                "group": m.get("group", ""), "icon": m.get("icon", ""),
                "running": m["id"] in self._procs, "managed": self._in_dir(m["path"]),
                "fav": bool(m.get("fav")), "last_run": m.get("last_run", 0), "added": m.get("added", 0),
                "shortcut": bool(m.get("shortcut")) and os.path.exists(m.get("shortcut_file", "")),
                "error": self._errors.get(m["id"], ""),
                "hotkey": m.get("hotkey", ""), "hotkey_ok": self._keys.ok.get(m["id"], not self._bg),
                "schedule": schedule.clean(m.get("schedule")),
            })
        s = self._data["settings"]
        state = {
            "macros": macros,
            "macro_dir": str(self._macro_dir()),
            "running": len(self._procs),
            "settings": {k: s.get(k) for k in ("v1", "v2", "default_version", "macro_dir", "font", "performance",
                                               "new_version", "theme", "accent", "update_repo", "stop_hotkey", "sort", "tray", "autostart")},
            "ahk": self._ahk_ready(),
            "hotkey_ok": self._hk.ok,
            "update": self._update_public(),
            "whats_new": self._whats_new(),
            "rolled_back": self._rolled_back,
        }
        state["rev"] = hashlib.md5(json.dumps(state, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        return state

    def start(self, macro_id):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        with self._lock:
            self._poll_procs()
            if macro_id in self._procs:
                return {"ok": True}                  # もう動いている(二重に動かさない)
            return self._launch(m, capture=True)

    def _launch(self, m, capture):
        """capture=True: エラーを受け取れる形で動かす(アプリの画面から)。False: そのまま動かす(ショートカットから)"""
        path = m["path"]
        if not os.path.exists(path):
            return {"ok": False, "error": f"ファイルが見つかりません:\n{path}"}
        ver = m.get("version", "auto")
        if ver == "auto":
            ver = detect_version(path) or self._data["settings"].get("default_version", "v1")
        exe = self._resolve_exe(ver)
        if not exe:
            return {"ok": False, "no_ahk": ver, "error": f"AutoHotkey {ver} が見つかりません。\n左下の「設定」で exe を選んでください。"}
        self._errors.pop(m["id"], None)
        try:
            if capture:
                flag = "/ErrorStdOut=UTF-8" if ver == "v2" else "/ErrorStdOut"
                proc = subprocess.Popen([exe, "/force", flag, path], cwd=os.path.dirname(path),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                chunks = []
                th = threading.Thread(target=self._reader, args=(proc, chunks), daemon=True)
                th.start()
                self._procs[m["id"]] = proc
                self._outs[m["id"]] = (chunks, th)
            else:
                subprocess.Popen([exe, "/force", path], cwd=os.path.dirname(path))
        except Exception as e:
            return {"ok": False, "error": f"起動できませんでした:\n{e}"}
        m["last_run"] = time.time()
        save_data(self._data)
        return {"ok": True}

    def run_headless(self, macro_id):
        """ショートカットから呼ばれる:画面を出さずに、マクロだけ動かす"""
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。(ライブラリから消されたかもしれません)"}
        return self._launch(m, capture=False)

    def stop_all(self):
        self._poll_procs()
        n = len(self._procs)
        self._stop_all()
        return {"ok": True, "count": n}

    def clear_error(self, macro_id):
        self._errors.pop(macro_id, None)
        return {"ok": True}

    def set_favorite(self, macro_id, on):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        m["fav"] = bool(on)
        save_data(self._data)
        return {"ok": True}

    def stop(self, macro_id):
        with self._lock:
            self._stop(macro_id)
        return {"ok": True}

    def open_macro_dir(self):
        try:
            self._macro_dir().mkdir(parents=True, exist_ok=True)
            os.startfile(str(self._macro_dir()))      # エクスプローラーで開く(Windows)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": f"フォルダを開けませんでした:\n{e}"}

    def open_location(self, macro_id):
        m = self._get(macro_id)
        if not m or not os.path.exists(m["path"]):
            return {"ok": False, "error": "ファイルが見つかりません。"}
        try:
            subprocess.Popen(f'explorer /select,"{os.path.normpath(m["path"])}"')
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def create_macro(self, name, version="v2", group="", shortcut=False):
        """新しい .ahk をつくって、ライブラリに入れる"""
        name = (name or "").strip() or "新しいマクロ"
        version = version if version in TEMPLATES else "v2"
        with self._lock:                        # 作っている途中で、フォルダの見張りが同じファイルを登録しないように
            try:
                path, group = self._new_path(name, (group or "").strip())
                path.write_bytes(TEMPLATES[version].replace("\n", "\r\n").encode("utf-8-sig"))   # 日本語が化けないよう BOM付き
            except Exception as e:
                return {"ok": False, "error": f"ファイルを作れませんでした:\n{e}"}
            macro = {"id": uuid.uuid4().hex, "name": name, "path": str(path), "version": version,
                     "group": group, "icon": "", "added": time.time()}
            self._data["macros"].append(macro)
            self._data["settings"]["new_version"] = version
            save_data(self._data)
        out = {"ok": True, "id": macro["id"]}
        if shortcut:
            r = self.set_shortcut(macro["id"], True)
            if not r["ok"]:
                out["shortcut_error"] = r["error"]
        return out

    def add_existing(self, fields):
        path = str(fields.get("path", "")).strip()
        name = str(fields.get("name", "")).strip()
        if not name or not path:
            return {"ok": False, "error": "名前とファイルを入れてください。"}
        if not os.path.isfile(path):
            return {"ok": False, "error": f"ファイルが見つかりません:\n{path}"}
        if any(norm(m["path"]) == norm(path) for m in self._data["macros"]):
            return {"ok": False, "error": "そのファイルは、もう登録されています。"}
        macro = {"id": uuid.uuid4().hex, "name": name, "path": path,
                 "version": fields.get("version") if fields.get("version") in ("auto", "v1", "v2") else "auto",
                 "group": str(fields.get("group", "")).strip(), "icon": str(fields.get("icon", "")).strip(),
                 "added": time.time()}
        self._data["macros"].append(macro)
        save_data(self._data)
        return {"ok": True, "id": macro["id"]}

    def update_macro(self, macro_id, fields):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        name = str(fields.get("name", "")).strip()
        path = str(fields.get("path", "")).strip()
        if not name or not path:
            return {"ok": False, "error": "名前とファイルを入れてください。"}
        renamed = m["name"] != name
        m["name"], m["path"] = name, path
        if fields.get("version") in ("auto", "v1", "v2"):
            m["version"] = fields["version"]
        m["group"] = str(fields.get("group", "")).strip()
        m["icon"] = str(fields.get("icon", "")).strip()
        save_data(self._data)
        if m.get("shortcut"):
            self._apply_shortcut(m)
        return {"ok": True}

    def delete_macro(self, macro_id):
        m = self._get(macro_id)
        if not m:
            return {"ok": True}
        self._stop(macro_id)
        self._remove_shortcut(m)
        shutil.rmtree(BACKUP_DIR / m["id"], ignore_errors=True)
        if self._in_dir(m["path"]):
            # 置き場所のフォルダの中のファイルは、ファイル自体を消さないと、また自動で出てきてしまう
            try:
                os.remove(m["path"])
            except FileNotFoundError:
                pass
            except Exception as e:
                return {"ok": False, "error": f"ファイルを消せませんでした:\n{e}"}
        self._data["macros"].remove(m)
        save_data(self._data)
        return {"ok": True}

    def read_file(self, macro_id):
        """.ahk の中身を読む(文字コードと改行を見分けて、保存のときに同じ形で書きもどす)"""
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        try:
            raw = Path(m["path"]).read_bytes()
        except Exception as e:
            return {"ok": False, "error": f"{m['path']}\n\n{e}"}
        return self._decode(raw)

    @staticmethod
    def _decode(raw):
        if raw.startswith(b"\xef\xbb\xbf"):
            enc, text = "utf-8-sig", raw.decode("utf-8-sig", errors="replace")
        else:
            try:
                enc, text = "utf-8", raw.decode("utf-8")
            except UnicodeDecodeError:
                enc, text = "cp932", raw.decode("cp932", errors="replace")
        crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        return {"ok": True, "text": text, "enc": enc, "crlf": crlf, "was_ascii": text.isascii()}

    # ---------- 編集まえの自動バックアップ
    def _backup(self, m):
        try:
            p = Path(m["path"])
            if not p.is_file():
                return
            d = BACKUP_DIR / m["id"]
            d.mkdir(parents=True, exist_ok=True)
            old = p.read_bytes()
            files = sorted(d.glob("*.ahk"))
            if files and files[-1].read_bytes() == old:
                return
            (d / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".ahk")).write_bytes(old)
            for f in sorted(d.glob("*.ahk"))[:-MAX_BACKUPS]:
                f.unlink()
        except Exception:
            pass

    def list_backups(self, macro_id):
        items = []
        d = BACKUP_DIR / macro_id
        if d.is_dir():
            for f in sorted(d.glob("*.ahk"), reverse=True):
                if not BACKUP_NAME.match(f.name):
                    continue
                t = datetime.strptime(f.name[:15], "%Y%m%d-%H%M%S")
                raw = f.read_bytes()
                items.append({"name": f.name, "time": t.strftime("%Y-%m-%d %H:%M:%S"), "size": len(raw),
                              "lines": raw.count(b"\n") + 1})
        return {"ok": True, "items": items}

    def read_backup(self, macro_id, name):
        if not BACKUP_NAME.match(str(name)) or not self._get(macro_id):
            return {"ok": False, "error": "バックアップが見つかりません。"}
        try:
            return self._decode((BACKUP_DIR / macro_id / name).read_bytes())
        except Exception as e:
            return {"ok": False, "error": f"読めませんでした:\n{e}"}

    def write_file(self, macro_id, text, enc="utf-8", crlf=False, was_ascii=True, force_utf8=False):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        out = text.replace("\r\n", "\n")
        if crlf:
            out = out.replace("\n", "\r\n")
        # 英数字だけだったファイルに日本語を足したときは、BOM付きにして文字化けを防ぐ
        if enc == "utf-8" and was_ascii and not text.isascii():
            enc = "utf-8-sig"
        if force_utf8 and enc == "cp932":
            enc = "utf-8-sig"
        try:
            data = out.encode(enc)
        except UnicodeEncodeError:
            return {"ok": False, "code": "encode",
                    "error": "いまの文字コード(Shift_JIS)では保存できない文字が入っています。"}
        try:
            if os.path.exists(m["path"]) and Path(m["path"]).read_bytes() != data:
                self._backup(m)
            Path(m["path"]).write_bytes(data)
        except Exception as e:
            return {"ok": False, "error": f"保存できませんでした:\n{e}"}
        return {"ok": True, "enc": enc, "was_ascii": text.isascii(), "running": macro_id in self._procs}

    def get_icon(self, path):
        """アイコン画像を、画面で使える形(data URL)にして返す"""
        try:
            p = Path(path)
            if not p.is_file() or p.stat().st_size > 4_000_000:
                return ""
            key = (str(p), p.stat().st_mtime)
            if key not in self._icon_cache:
                mime = mimetypes.guess_type(str(p))[0] or "image/png"
                self._icon_cache[key] = "data:%s;base64,%s" % (mime, base64.b64encode(p.read_bytes()).decode("ascii"))
            return self._icon_cache[key]
        except Exception:
            return ""

    def pick(self, kind):
        """ファイル/フォルダを選ぶ窓を出す。選ばれたパスを返す(やめたら空)"""
        w = self._window
        try:
            if kind == "dir":
                res = w.create_file_dialog(_dialog_const("FOLDER"))
            else:
                types = {
                    "ahk": ("AutoHotkey (*.ahk)", "すべてのファイル (*.*)"),
                    "icon": ("画像 (*.png;*.jpg;*.jpeg;*.ico;*.bmp;*.gif)", "すべてのファイル (*.*)"),
                    "exe": ("プログラム (*.exe)", "すべてのファイル (*.*)"),
                }.get(kind, ("すべてのファイル (*.*)",))
                res = w.create_file_dialog(_dialog_const("OPEN"), allow_multiple=False, file_types=types)
            return str(res[0]) if res else ""
        except Exception:
            return ""

    def get_detected_ahk(self):
        return find_ahk()

    def save_settings(self, s):
        """送られてきた項目だけ、かえて保存する(設定は、変えた瞬間に1つずつ送られてくる)"""
        st = self._data["settings"]
        if "macro_dir" in s:
            new_dir = str(s.get("macro_dir", "")).strip() or str(DEFAULT_MACRO_DIR)
            if norm(new_dir) != norm(self._macro_dir()):
                try:
                    Path(new_dir).mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    return {"ok": False, "error": f"そのフォルダは使えません:\n{e}"}
                self._change_macro_dir(new_dir)
        for key in ("v1", "v2"):
            if key in s:
                st[key] = str(s.get(key, "")).strip()
        if s.get("default_version") in ("v1", "v2"):
            st["default_version"] = s["default_version"]
        if "font" in s:
            st["font"] = str(s.get("font", "")).strip()
        if "performance" in s:
            st["performance"] = bool(s.get("performance"))
        if s.get("theme") in ("dark", "light", "oled", "system"):
            st["theme"] = s["theme"]
        if s.get("accent") in ("green", "blue", "purple", "pink", "orange"):
            st["accent"] = s["accent"]
        if s.get("sort") in SORTS:
            st["sort"] = s["sort"]
        if "stop_hotkey" in s:
            spec = str(s.get("stop_hotkey", "")).strip()
            if spec and not hotkey.parse(spec):
                return {"ok": False, "error": "そのキーの書き方は使えません。\n例: Ctrl+Alt+F12  (Ctrl / Alt / Shift / Win を1つ以上 + キー)"}
            used = next((m for m in self._data["macros"] if spec and hotkey.parse(m.get("hotkey", "")) == hotkey.parse(spec)), None)
            if used:
                return {"ok": False, "error": f"そのキーは「{used['name']}」の起動キーで使っています。"}
            st["stop_hotkey"] = hotkey.normalize(spec) if spec else ""
            self.start_hotkey()
        if "autostart" in s:
            on = bool(s["autostart"])
            if on and not getattr(sys, "frozen", False):
                return {"ok": False, "error": "いまは .exe ではなく、ソースから動かしているので、使えません。"}
            try:
                if os.name == "nt":
                    winint.set_autostart(on)
            except OSError as e:
                return {"ok": False, "error": f"設定できませんでした:\n{e}"}
            st["autostart"] = on
        if "tray" in s:
            st["tray"] = bool(s["tray"])
            if self._window:
                self._apply_tray()
        if "update_repo" in s:
            repo = str(s.get("update_repo", "")).strip()
            if repo and not updater.valid_repo(repo):
                return {"ok": False, "error": "更新元の名前が正しくありません。\n(例: ユーザー名/リポジトリ名)"}
            st["update_repo"] = repo or DEFAULT_UPDATE_REPO
            self._update["state"] = "none"
            self._update["available"] = False
        save_data(self._data)
        return {"ok": True}

    # ---------- AIで作る / 日本語にする(Claude・ChatGPT・Gemini)
    def _ai_provider(self):
        p = self._data["settings"].get("ai_provider")
        return p if p in ai_client.PROVIDERS else ai_client.DEFAULT_PROVIDER

    def _ai_conf(self, provider=None):
        """(サービス, キー, モデル)。むかしの形(ai_key / ai_model)は Claude のものとして読む"""
        st = self._data["settings"]
        p = provider or self._ai_provider()
        blob = (st.get("ai_keys") or {}).get(p, "")
        model = (st.get("ai_models") or {}).get(p, "")
        if p == "claude":
            blob = blob or st.get("ai_key", "")
            model = model or st.get("ai_model", "")
        return p, ai_client.unprotect(blob), model or ai_client.PROVIDERS[p]["model"]

    def get_ai_info(self):
        p, key, model = self._ai_conf()
        provs = []
        for pid, cfg in ai_client.PROVIDERS.items():
            _, k, m = self._ai_conf(pid)
            provs.append({"id": pid, "label": cfg["label"], "has_key": bool(k), "model": m,
                          "key_hint": cfg["key_hint"], "site": cfg["site"], "default_model": cfg["model"]})
        return {"provider": p, "has_key": bool(key), "hint": ("…" + key[-4:]) if len(key) >= 8 else ("設定ずみ" if key else ""),
                "model": model, "providers": provs}

    def save_ai_settings(self, patch):
        st = self._data["settings"]
        if patch.get("provider") in ai_client.PROVIDERS:
            st["ai_provider"] = patch["provider"]
        p = self._ai_provider()
        keys = st.setdefault("ai_keys", {})
        models = st.setdefault("ai_models", {})
        if patch.get("clear_key"):
            keys.pop(p, None)
            if p == "claude":
                st["ai_key"] = ""
        elif str(patch.get("api_key", "")).strip():
            keys[p] = ai_client.protect(str(patch["api_key"]).strip())
            if p == "claude":
                st["ai_key"] = ""
        if "model" in patch:
            m = str(patch.get("model", "")).strip()
            if m:
                models[p] = m
            else:
                models.pop(p, None)
            if p == "claude":
                st["ai_model"] = ""
        save_data(self._data)
        return {"ok": True}

    def _ai_no_key(self):
        label = ai_client.PROVIDERS[self._ai_provider()]["label"]
        return f"まだ {label} のAPIキーが入っていません。設定の「AI・翻訳」で、キーを入れてね。"

    def ai_generate(self, macro_id, prompt, use_current=False):
        st = self._data["settings"]
        prov, key, model = self._ai_conf()
        if not key:
            return {"ok": False, "code": "", "no_key": True, "error": self._ai_no_key()}
        if not str(prompt or "").strip():
            return {"ok": False, "code": "", "error": "作りたいものを、文章で書いてね。"}
        m = self._get(macro_id)
        ver = (self._resolved_version(m) if m else None) or st.get("new_version") or "v2"
        cur = ""
        if use_current and m:
            try:
                cur = Path(m["path"]).read_text(encoding=self._guess_enc(m["path"]), errors="replace")
            except Exception:
                cur = ""
        return ai_client.generate(key, model, str(prompt), ver, cur, provider=prov)

    def ai_explain(self, text):
        """コードやエラーの文章を、やさしい日本語で説明してもらう"""
        prov, key, model = self._ai_conf()
        if not key:
            return {"ok": False, "text": "", "no_key": True, "error": self._ai_no_key()}
        return ai_client.explain(key, model, str(text or ""), provider=prov)

    def ai_explain_error(self, macro_id):
        err = self._errors.get(macro_id, "")
        if not err:
            return {"ok": False, "text": "", "error": "説明するエラーがありません。"}
        return self.ai_explain("【エラー】\n" + err)

    @staticmethod
    def _guess_enc(path):
        raw = Path(path).read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig"
        try:
            raw.decode("utf-8"); return "utf-8"
        except UnicodeDecodeError:
            return "cp932"

    # ---------- 自動アップデート
    def _update_public(self):
        u = self._update
        return {"state": u["state"], "available": u["available"], "version": u["version"], "verified": u["verified"],
                "progress": u["progress"], "error": u["error"], "frozen": bool(getattr(sys, "frozen", False)),
                "notes": u.get("notes", "")[:3000]}

    def _whats_new(self):
        """入れかえのあと、はじめて開いたときだけ「何が変わったか」を見せる"""
        p = self._data["settings"].get("pending_notes")
        if not p:
            return None
        if updater.is_newer(APP_VERSION, p.get("version", "")):      # もっと新しい版になっている → もう見せない
            self._data["settings"].pop("pending_notes", None)
            save_data(self._data)
            return None
        if p.get("version") == APP_VERSION:
            return {"version": p["version"], "notes": p.get("notes", "")[:3000]}
        return None

    def _read_rollback(self):
        """入れかえバッチが前の版にもどしていたら、その版をおぼえる(自動では、もうすすめない)"""
        self._rolled_back = ""
        try:
            ver = UPDATE_BACK.read_text(encoding="ascii", errors="replace").strip()
        except OSError:
            return
        if not re.fullmatch(r"\d+(\.\d+)*", ver) or not updater.is_newer(ver, APP_VERSION):
            return
        self._rolled_back = ver
        st = self._data["settings"]
        if st.get("bad_version") != ver or "pending_notes" in st:
            st["bad_version"] = ver
            st.pop("pending_notes", None)
            save_data(self._data)

    def ack_rollback(self):
        self._rolled_back = ""
        try:
            UPDATE_BACK.unlink()
        except OSError:
            pass
        return {"ok": True}

    def boot_ok(self):
        """画面がちゃんと出たら呼ばれる。入れかえバッチは、これを見て「成功」と決める"""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            UPDATE_OK.write_text(APP_VERSION, encoding="ascii")
        except OSError as e:
            return {"ok": False, "error": str(e)}
        if self._is_installed():
            threading.Thread(target=self._sync_install, daemon=True).start()
        if self._data["settings"].get("autostart") and getattr(sys, "frozen", False) and os.name == "nt":
            try:
                winint.set_autostart(True)             # exe の場所が変わっていたら、いまの場所に直す
            except OSError:
                pass
        return {"ok": True}

    # ---------- インストーラーで入れたとき
    def _is_installed(self):
        """いま動いているのが、インストーラーで入れた exe か"""
        if os.name != "nt" or not getattr(sys, "frozen", False):
            return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
                loc = winreg.QueryValueEx(k, "InstallLocation")[0]
            return os.path.normcase(os.path.normpath(loc)) == os.path.normcase(os.path.dirname(sys.executable))
        except OSError:
            return False

    def _sync_install(self):
        """右上のボタンで入れかえたあとも、Windows の設定に出る版の番号を合わせる。
        前に別の場所の exe で作ったマクロのショートカットは、いまの exe に向けなおす"""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
                if winreg.QueryValueEx(k, "DisplayVersion")[0] != APP_VERSION:
                    winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        except OSError:
            pass
        st = self._data["settings"]
        if st.get("shortcut_exe") == sys.executable:
            return
        done = True
        for m in list(self._data["macros"]):
            f = m.get("shortcut_file", "")
            if m.get("shortcut") and f and is_inside(f, self._shortcut_dir()) and os.path.exists(f):
                try:
                    self._write_lnk(f, *self._lnk_args(m))
                except Exception:
                    done = False
        if done:
            st["shortcut_exe"] = sys.executable
            save_data(self._data)

    def ack_whats_new(self):
        self._data["settings"].pop("pending_notes", None)
        save_data(self._data)
        return {"ok": True}

    def check_update(self, manual=False):
        repo = self._data["settings"].get("update_repo", "")
        u = self._update
        if u["state"] in ("downloading", "ready"):
            return self._update_public()
        if not repo:
            u.update(state="none", available=False)
            return self._update_public()
        r = updater.check(repo, APP_VERSION)
        if not r["ok"]:
            u.update(state="error", available=False, error=r["error"])
        elif r["available"] and not manual and r["version"] == self._data["settings"].get("bad_version"):
            # 前に起動できなかった版は、自分からはすすめない(「いま調べる」を押したときだけ出す)
            u.update(state="idle", available=False, error="", version=r["version"], page_url=r["page_url"])
        elif r["available"]:
            u.update(state="idle", available=True, version=r["version"], verified=bool(r["sha256"]), error="",
                     asset_url=r["asset_url"], page_url=r["page_url"], sha256=r["sha256"], progress=0, notes=r["notes"])
        else:
            u.update(state="idle", available=False, error="", version=r["version"], page_url=r["page_url"])
        return self._update_public()

    def open_release_page(self):
        url = self._update.get("page_url") or ""
        repo = self._data["settings"].get("update_repo", "")
        if not url and updater.valid_repo(repo):
            url = f"https://github.com/{repo}/releases"
        if not url.startswith("https://github.com/"):
            return {"ok": False, "error": "配布ページがわかりません。"}
        try:
            import webbrowser
            webbrowser.open(url)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def install_update(self):
        u = self._update
        if not u["available"]:
            return {"ok": False, "error": "新しい版がありません。"}
        if not getattr(sys, "frozen", False):
            return {"ok": False, "page": True,
                    "error": "いまは .exe ではなく、ソースから動かしているので、自動で入れかえられません。配布ページを開いてね。"}
        if not u["verified"]:
            return {"ok": False, "page": True,
                    "error": "安全の確認用データがないので、自動では入れかえません。配布ページを開いてね。"}
        if u["state"] == "downloading":
            return {"ok": True}
        u.update(state="downloading", progress=0, error="")
        threading.Thread(target=self._do_update, daemon=True).start()
        return {"ok": True}

    def _do_update(self):
        u = self._update
        cur = sys.executable
        new = cur + ".new"
        r = updater.download(u["asset_url"], new, u["sha256"], progress=lambda p: u.update(progress=p))
        if not r["ok"]:
            u.update(state="error", error=r["error"])
            return
        try:
            shutil.copy2(cur, cur + ".bak")               # もどせるように、いまの版の控えを1つ残す
        except OSError as e:
            try:
                os.remove(new)
            except OSError:
                pass
            u.update(state="error", error=f"いまの版の控えを作れなかったので、入れかえませんでした。\n{e}")
            return
        try:
            self._stop_all()
            self.ack_rollback()
            self._data["settings"]["pending_notes"] = {"version": u["version"], "notes": u.get("notes", "")}
            save_data(self._data)
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            bat = DATA_DIR / "update.bat"
            script = updater.swap_script(new, cur, os.getpid(), str(DATA_DIR / "update.log"),
                                         str(UPDATE_OK), str(UPDATE_BACK), u["version"])
            bat.write_bytes(script.encode("cp932", errors="replace"))     # write_text だと改行が \r\r\n になって、バッチがこわれる
            u.update(state="ready")
            # PyInstaller の「onefile」から開きなおすとき、前の一時フォルダの目印を引きつがないようにする
            env = {k: v for k, v in os.environ.items() if k != "_MEIPASS2" and not k.startswith("_PYI")}
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=flags, close_fds=True, env=env)
        except Exception as e:
            u.update(state="error", error=f"入れかえの用意に失敗しました。\n{e}")
            return
        self._quit()

    def ai_fix(self, macro_id):
        """エラーが出たマクロを、AIに直してもらう"""
        err = self._errors.get(macro_id, "")
        if not err:
            return {"ok": False, "code": "", "error": "直すエラーがありません。"}
        prompt = ("このマクロを動かしたら、次のエラーが出ました。エラーの原因を直した、コード全文を返してください。\n\n【エラー】\n" + err)
        return self.ai_generate(macro_id, prompt, True)

    # ---------- マクロごとのショートカット(スタートメニュー)
    def _shortcut_dir(self):
        return DATA_DIR.parent / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "AHK Launcher"

    def _write_lnk(self, lnk, target, args, workdir, icon, desc):
        if os.name != "nt":
            raise OSError("ショートカットは Windows だけで作れます。")
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:AHKL_LNK);"
              "$s.TargetPath=$env:AHKL_TARGET;$s.Arguments=$env:AHKL_ARGS;$s.WorkingDirectory=$env:AHKL_WD;"
              "if($env:AHKL_ICON){$s.IconLocation=$env:AHKL_ICON};$s.Description=$env:AHKL_DESC;$s.Save()")
        env = {**os.environ, "AHKL_LNK": str(lnk), "AHKL_TARGET": target, "AHKL_ARGS": args,
               "AHKL_WD": workdir, "AHKL_ICON": icon, "AHKL_DESC": desc}
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           env=env, capture_output=True, timeout=30, creationflags=0x08000000)
        if r.returncode != 0 or not Path(lnk).exists():
            raise OSError(_decode_out(r.stderr).strip() or "ショートカットを作れませんでした。")

    def _remove_shortcut(self, m):
        f = m.get("shortcut_file", "")
        if f and is_inside(f, self._shortcut_dir()):
            try:
                os.remove(f)
            except OSError:
                pass
        m["shortcut"], m["shortcut_file"] = False, ""

    def _apply_shortcut(self, m):
        self._remove_shortcut(m)
        d = self._shortcut_dir()
        d.mkdir(parents=True, exist_ok=True)
        base = safe_filename(m["name"]) or "マクロ"
        lnk = d / f"{base}.lnk"
        if lnk.exists():
            lnk = d / f"{base} ({m['id'][:4]}).lnk"
        self._write_lnk(lnk, *self._lnk_args(m))
        m["shortcut"], m["shortcut_file"] = True, str(lnk)
        save_data(self._data)

    def _lnk_args(self, m):
        """ショートカットの中身(動かす exe、引数、フォルダ、アイコン、説明)"""
        icon_path = m.get("icon", "")
        if getattr(sys, "frozen", False):
            target, args = sys.executable, f"--run {m['id']}"
            icon = icon_path if icon_path.lower().endswith(".ico") and os.path.exists(icon_path) else sys.executable
        else:
            pyw = Path(sys.executable).with_name("pythonw.exe")
            target = str(pyw if pyw.exists() else sys.executable)
            args = f'"{Path(__file__).resolve()}" --run {m["id"]}'
            icon = icon_path if icon_path.lower().endswith(".ico") and os.path.exists(icon_path) else ""
        return target, args, os.path.dirname(m["path"]), icon, f"{m['name']} (AHK Launcher)"

    def set_shortcut(self, macro_id, on):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        try:
            if on:
                self._apply_shortcut(m)
            else:
                self._remove_shortcut(m)
                save_data(self._data)
        except Exception as e:
            m["shortcut"], m["shortcut_file"] = False, ""
            save_data(self._data)
            return {"ok": False, "error": f"ショートカットを作れませんでした:\n{e}"}
        return {"ok": True}

    def open_shortcut_dir(self):
        d = self._shortcut_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(d))
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------- 「ぜんぶ止める」のキー
    def start_hotkey(self):
        spec = self._data["settings"].get("stop_hotkey", DEFAULT_STOP_KEY)
        return self._hk.start(spec) if spec else (self._hk.stop() or False)

    def get_info(self):
        """「このアプリについて」に出す情報"""
        try:
            import platform
            os_text = ("Windows " + platform.version()) if os.name == "nt" else platform.platform()
        except Exception:
            os_text = ""
        return {"app": APP_NAME, "version": APP_VERSION, "os": os_text, "data_dir": str(DATA_DIR)}

    def open_data_dir(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(str(DATA_DIR))
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def set_performance(self, on):
        self._data["settings"]["performance"] = bool(on)
        save_data(self._data)
        return {"ok": True}

    def set_dirty(self, flag):
        self._dirty = bool(flag)
        return {"ok": True}


# ---------------------------------------------------------------- 起動
def _decode_out(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp932", errors="replace")


def _message_box(text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, APP_NAME, 0x10)
    except Exception:
        print(text)


def _hold_mutex():
    """動いているあいだ印を出しておく(インストーラーが「先にアプリをとじてね」と言えるように)"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        f = ctypes.windll.kernel32.CreateMutexW
        f.restype, f.argtypes = ctypes.c_void_p, (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
        return f(None, 0, MUTEX_NAME)
    except Exception:
        return None


def _window_bg(theme):
    """画面が出る前の背景色(テーマと同じ色にして、ちらつきを防ぐ)"""
    if theme == "system":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                theme = "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 1 else "dark"
        except Exception:
            theme = "dark"
    return {"light": "#eef0f3", "oled": "#000000"}.get(theme, BG)


def main():
    if "--run" in sys.argv:                       # ショートカットから:画面は出さずに、マクロだけ動かす
        i = sys.argv.index("--run")
        r = Api().run_headless(sys.argv[i + 1] if i + 1 < len(sys.argv) else "")
        if not r["ok"]:
            _message_box(r["error"])
        return
    try:
        import webview
    except Exception as e:
        _message_box(f"pywebview が見つかりません。\n{e}")
        return
    single = winint.SingleInstance(DATA_DIR)
    if not single.acquire():                      # もう開いている(トレイにかくれている) → そちらの画面が出る
        return
    _mutex = _hold_mutex()                        # noqa: F841(アプリがおわるまで持っておく)
    api = Api()
    index = os.path.join(resource_path("web"), "index.html")
    hidden = "--tray" in sys.argv and bool(api._data["settings"].get("tray", True))
    window = webview.create_window(
        APP_NAME, url=index, js_api=api, hidden=hidden, width=1100, height=720, min_size=(780, 500),
        background_color=_window_bg(api._data["settings"].get("theme", "dark")))
    api._window = window
    window.events.closing += api._on_closing
    window.events.closed += api._on_closed
    window.events.shown += lambda: api._on_shown(hidden)
    single.listen(api._show_window)
    api.start_hotkey()
    api._start_background()
    try:
        webview.start(gui="edgechromium" if os.name == "nt" else None, debug=bool(os.environ.get("AHK_LAUNCHER_DEBUG")))
    except Exception as e:
        _message_box(
            "画面を開けませんでした。\nMicrosoft Edge WebView2 ランタイムが入っていない可能性があります。\n"
            "(Windows 10/11 には、ふつう最初から入っています)\n\n" + str(e))
    with _save_lock:            # 書きかけの保存があれば、終わるまで待つ
        os._exit(0)             # ふつうに終わろうとすると、.NET の後片づけで止まって、見えないまま残ることがある


if __name__ == "__main__":
    main()
