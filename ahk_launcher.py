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
import subprocess
import sys
import threading
import uuid
from pathlib import Path

import ai_client
import updater

APP_NAME = "AHK Launcher"
APP_VERSION = "0.5.0"
DEFAULT_UPDATE_REPO = "rannrina7-eng/AHK-Launcher"   # 新しい版をくばっている場所(GitHub)
BG = "#16181c"
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AHKLauncher"
DATA_FILE = DATA_DIR / "data.json"
DEFAULT_MACRO_DIR = DATA_DIR / "Macros"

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
                     "update_repo": DEFAULT_UPDATE_REPO, "ai_model": ai_client.DEFAULT_MODEL, "ai_key": ""},
        "macros": [],
    }
    try:
        if DATA_FILE.exists():
            loaded = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            data["settings"].update(loaded.get("settings", {}))
            data["macros"] = loaded.get("macros", [])
    except Exception:
        pass
    return data


def save_data(data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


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
    return {"OPEN": webview.OPEN_DIALOG, "FOLDER": webview.FOLDER_DIALOG}[name]


# ---------------------------------------------------------------- JS から呼ばれる窓口
class Api:
    """画面(JavaScript)から呼ばれる関数たち。
    ※ アンダースコア(_)で始まるものは、画面からは見えません。"""

    def __init__(self):
        self._data = load_data()
        self._procs = {}            # id -> Popen
        self._window = None
        self._dirty = False         # コードの画面に、保存していない変更があるか
        self._ver_cache = {}
        self._icon_cache = {}
        self._detected = None
        self._update = {"state": "none", "available": False, "version": "", "verified": False,
                        "progress": 0, "error": "", "asset_url": "", "page_url": "", "sha256": ""}
        self._quit = lambda: os._exit(0)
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
            del self._procs[i]

    def _stop(self, macro_id):
        proc = self._procs.pop(macro_id, None)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    def _stop_all(self):
        for i in list(self._procs):
            self._stop(i)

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
                "group": rel.parts[0] if len(rel.parts) > 1 else "", "icon": "",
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
        self._poll_procs()
        self._sync_folder()
        macros = []
        for m in self._data["macros"]:
            macros.append({
                "id": m["id"], "name": m["name"], "path": m["path"], "filename": os.path.basename(m["path"]),
                "version": m.get("version", "auto"), "resolved": self._resolved_version(m),
                "group": m.get("group", ""), "icon": m.get("icon", ""),
                "running": m["id"] in self._procs, "managed": self._in_dir(m["path"]),
            })
        s = self._data["settings"]
        state = {
            "macros": macros,
            "macro_dir": str(self._macro_dir()),
            "running": len(self._procs),
            "settings": {k: s.get(k) for k in ("v1", "v2", "default_version", "macro_dir", "font", "performance",
                                               "new_version", "theme", "accent", "update_repo")},
            "update": self._update_public(),
        }
        state["rev"] = hashlib.md5(json.dumps(state, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        return state

    def start(self, macro_id):
        m = self._get(macro_id)
        if not m:
            return {"ok": False, "error": "マクロが見つかりません。"}
        path = m["path"]
        if not os.path.exists(path):
            return {"ok": False, "error": f"ファイルが見つかりません:\n{path}"}
        ver = m.get("version", "auto")
        if ver == "auto":
            ver = detect_version(path) or self._data["settings"].get("default_version", "v1")
        exe = self._resolve_exe(ver)
        if not exe:
            return {"ok": False, "error": f"AutoHotkey {ver} が見つかりません。\n左下の「設定」で exe を選んでください。"}
        try:
            self._procs[macro_id] = subprocess.Popen([exe, "/force", path], cwd=os.path.dirname(path))
        except Exception as e:
            return {"ok": False, "error": f"起動できませんでした:\n{e}"}
        return {"ok": True}

    def stop(self, macro_id):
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

    def create_macro(self, name, version="v2", group=""):
        """新しい .ahk をつくって、ライブラリに入れる"""
        name = (name or "").strip() or "新しいマクロ"
        version = version if version in TEMPLATES else "v2"
        group = (group or "").strip()
        try:
            folder = self._macro_dir()
            gname = safe_filename(group)
            if gname:
                folder = folder / gname
            folder.mkdir(parents=True, exist_ok=True)
            base = safe_filename(name) or "新しいマクロ"
            path = folder / f"{base}.ahk"
            n = 2
            while path.exists():
                path = folder / f"{base} ({n}).ahk"
                n += 1
            path.write_bytes(TEMPLATES[version].replace("\n", "\r\n").encode("utf-8-sig"))   # 日本語が化けないよう BOM付き
        except Exception as e:
            return {"ok": False, "error": f"ファイルを作れませんでした:\n{e}"}
        macro = {"id": uuid.uuid4().hex, "name": name, "path": str(path), "version": version,
                 "group": group if gname else "", "icon": ""}
        self._data["macros"].append(macro)
        self._data["settings"]["new_version"] = version
        save_data(self._data)
        return {"ok": True, "id": macro["id"]}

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
                 "group": str(fields.get("group", "")).strip(), "icon": str(fields.get("icon", "")).strip()}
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
        m["name"], m["path"] = name, path
        if fields.get("version") in ("auto", "v1", "v2"):
            m["version"] = fields["version"]
        m["group"] = str(fields.get("group", "")).strip()
        m["icon"] = str(fields.get("icon", "")).strip()
        save_data(self._data)
        return {"ok": True}

    def delete_macro(self, macro_id):
        m = self._get(macro_id)
        if not m:
            return {"ok": True}
        self._stop(macro_id)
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
        if self._detected is None:
            self._detected = find_ahk()
        return self._detected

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
        if "update_repo" in s:
            repo = str(s.get("update_repo", "")).strip()
            if repo and not updater.valid_repo(repo):
                return {"ok": False, "error": "更新元の名前が正しくありません。\n(例: ユーザー名/リポジトリ名)"}
            st["update_repo"] = repo
            self._update["state"] = "none"
            self._update["available"] = False
        save_data(self._data)
        return {"ok": True}

    # ---------- AIで作る
    def get_ai_info(self):
        st = self._data["settings"]
        key = ai_client.unprotect(st.get("ai_key", ""))
        return {"has_key": bool(key), "hint": ("…" + key[-4:]) if len(key) >= 8 else ("設定ずみ" if key else ""),
                "model": st.get("ai_model") or ai_client.DEFAULT_MODEL}

    def save_ai_settings(self, patch):
        st = self._data["settings"]
        if patch.get("clear_key"):
            st["ai_key"] = ""
        elif str(patch.get("api_key", "")).strip():
            st["ai_key"] = ai_client.protect(str(patch["api_key"]).strip())
        if "model" in patch:
            st["ai_model"] = str(patch.get("model", "")).strip() or ai_client.DEFAULT_MODEL
        save_data(self._data)
        return {"ok": True}

    def ai_generate(self, macro_id, prompt, use_current=False):
        st = self._data["settings"]
        key = ai_client.unprotect(st.get("ai_key", ""))
        if not key:
            return {"ok": False, "code": "", "no_key": True,
                    "error": "まだAPIキーが入っていません。設定の「AI・翻訳」で、キーを入れてね。"}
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
        return ai_client.generate(key, st.get("ai_model") or ai_client.DEFAULT_MODEL, str(prompt), ver, cur)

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
                "progress": u["progress"], "error": u["error"], "frozen": bool(getattr(sys, "frozen", False))}

    def check_update(self):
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
        elif r["available"]:
            u.update(state="idle", available=True, version=r["version"], verified=bool(r["sha256"]), error="",
                     asset_url=r["asset_url"], page_url=r["page_url"], sha256=r["sha256"], progress=0)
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
            self._stop_all()
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            bat = DATA_DIR / "update.bat"
            bat.write_text(updater.swap_script(new, cur, os.getpid()), encoding="cp932", errors="replace")
            u.update(state="ready")
            flags = 0x00000008 | 0x08000000 if os.name == "nt" else 0   # DETACHED_PROCESS | CREATE_NO_WINDOW
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=flags, close_fds=True)
        except Exception as e:
            u.update(state="error", error=f"入れかえの用意に失敗しました。\n{e}")
            return
        self._quit()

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
def _message_box(text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, APP_NAME, 0x10)
    except Exception:
        print(text)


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
    try:
        import webview
    except Exception as e:
        _message_box(f"pywebview が見つかりません。\n{e}")
        return
    api = Api()
    index = os.path.join(resource_path("web"), "index.html")
    window = webview.create_window(
        APP_NAME, url=index, js_api=api, width=1100, height=720, min_size=(780, 500),
        background_color=_window_bg(api._data["settings"].get("theme", "dark")))
    api._window = window
    window.events.closing += api._on_closing
    try:
        webview.start(gui="edgechromium" if os.name == "nt" else None, debug=bool(os.environ.get("AHK_LAUNCHER_DEBUG")))
    except Exception as e:
        _message_box(
            "画面を開けませんでした。\nMicrosoft Edge WebView2 ランタイムが入っていない可能性があります。\n"
            "(Windows 10/11 には、ふつう最初から入っています)\n\n" + str(e))


if __name__ == "__main__":
    main()
