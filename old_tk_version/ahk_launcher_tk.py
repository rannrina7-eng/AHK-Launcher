"""
AHK Launcher - Modrinth App 風のAutoHotkeyマクロランチャー
- 「マクロの置き場所」フォルダに .ahk を入れると、自動でライブラリに追加
- ▷プレイ / ■ストップ で起動・停止
- カードの </> ボタンで詳細画面を開いて、.ahk の中身を見たり、書きかえたりできる
- 「＋新しいマクロ」で、ファイルがなくても .ahk を自動で作れる
- 左上の ‹ › で「もどる / すすむ」(マウスのサイドボタン、Alt+←/→ も使える)
- AutoHotkey v1 / v2 の両対応
- 設定:マクロの置き場所 / AutoHotkeyの場所 / フォント / パフォーマンスモード
"""
import glob
import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw

APP_NAME = "AHK Launcher"
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AHKLauncher"
DATA_FILE = DATA_DIR / "data.json"
DEFAULT_MACRO_DIR = DATA_DIR / "Macros"

# ---- 色(Modrinth風のダークテーマ) ----
BG = "#16181c"
SIDEBAR = "#0f1114"
CARD = "#1f2227"
CARD_HOVER = "#272b31"
GREEN = "#1bd96a"
GREEN_DIM = "#0d7a3d"
GREEN_HOVER = "#17b85a"
GREEN_BG = "#12301f"
RED = "#e5484d"
RED_HOVER = "#c93b40"
ORANGE = "#f5a524"
TEXT = "#e6e8eb"
SUB = "#9aa0a8"
ICON_GRAY = "#aeb4bc"
FIELD = "#2a2e35"
EDITOR_BG = "#101216"
TILE_COLORS = ["#e0457b", "#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#14b8a6", "#ef4444"]

FONT_DEFAULT = "Yu Gothic UI"
FONT = FONT_DEFAULT      # 設定で変えられる(App.apply_font)
FONT_CANDIDATES = [
    "Yu Gothic UI", "Meiryo UI", "Meiryo", "Yu Gothic", "BIZ UDPGothic", "BIZ UDGothic", "MS UI Gothic",
    "MS PGothic", "Noto Sans JP", "Noto Sans CJK JP", "M PLUS Rounded 1c", "Zen Maru Gothic", "Kosugi Maru",
    "Segoe UI", "Tahoma", "Verdana", "Arial", "Comic Sans MS",
]
VERSION_CHOICES = ["自動", "v1", "v2"]
ALL_GROUPS = "すべて"
RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS

# パフォーマンスモード(True のとき、アニメーションを全部止める)
STATE = {"perf": False}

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
def norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def is_inside(path, folder):
    try:
        f = norm(folder)
        return os.path.commonpath([norm(path), f]) == f
    except ValueError:
        return False


def safe_filename(name):
    s = re.sub(r'[\\/:*?"<>|]', "_", name).strip().rstrip(".")
    return s


def lerp_hex(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def ease_out(t):
    return 1 - (1 - t) ** 3


def tween(widget, ms, update, done=None):
    """ms ミリ秒かけて、update(0→1) を呼ぶ。パフォーマンスモードのときは、すぐ終わらせる"""
    if STATE["perf"] or ms <= 0:
        update(1.0)
        if done:
            done()
        return
    start = time.perf_counter()

    def tick():
        try:
            t = min(1.0, (time.perf_counter() - start) * 1000 / ms)
            update(ease_out(t))
            if t < 1.0:
                widget.after(15, tick)
            elif done:
                done()
        except tk.TclError:
            pass

    tick()


def _reset_alpha(win):
    try:
        win.attributes("-alpha", 1.0)
    except tk.TclError:
        pass


def fade_in(win, ms=150):
    """ウィンドウをふわっと出す"""
    if STATE["perf"]:
        return
    try:
        win.attributes("-alpha", 0.0)
    except tk.TclError:
        return
    tween(win, ms, lambda t: win.attributes("-alpha", t), lambda: _reset_alpha(win))
    win.after(1000, lambda: _reset_alpha(win))   # 万が一のとき、透明のままにならないように


def make_icon(kind, color, size=26):
    """線のアイコンを描く(なめらかにするため4倍で描いて縮小)"""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = int(s * 0.085)
    if kind == "play":
        pts = [(s * 0.32, s * 0.20), (s * 0.32, s * 0.80), (s * 0.80, s * 0.50)]
        d.line(pts + [pts[0]], fill=color, width=w, joint="curve")
    elif kind == "compass":
        d.ellipse((s * 0.10, s * 0.10, s * 0.90, s * 0.90), outline=color, width=w)
        pts = [(s * 0.66, s * 0.34), (s * 0.55, s * 0.55), (s * 0.34, s * 0.66), (s * 0.45, s * 0.45)]
        d.line(pts + [pts[0]], fill=color, width=int(w * 0.8), joint="curve")
    elif kind == "code":  # </>
        wc = int(s * 0.10)
        d.line([(s * 0.34, s * 0.26), (s * 0.10, s * 0.50), (s * 0.34, s * 0.74)], fill=color, width=wc, joint="curve")
        d.line([(s * 0.66, s * 0.26), (s * 0.90, s * 0.50), (s * 0.66, s * 0.74)], fill=color, width=wc, joint="curve")
        d.line([(s * 0.56, s * 0.20), (s * 0.44, s * 0.80)], fill=color, width=wc)
    elif kind == "sparkle":  # AI(キラキラ)
        pts = [(0.50, 0.08), (0.60, 0.40), (0.92, 0.50), (0.60, 0.60),
               (0.50, 0.92), (0.40, 0.60), (0.08, 0.50), (0.40, 0.40)]
        pts = [(x * s, y * s) for x, y in pts]
        d.line(pts + [pts[0]], fill=color, width=w, joint="curve")
    elif kind == "globe":  # 翻訳(地球)
        d.ellipse((s * 0.10, s * 0.10, s * 0.90, s * 0.90), outline=color, width=w)
        d.ellipse((s * 0.32, s * 0.10, s * 0.68, s * 0.90), outline=color, width=w)
        d.line([(s * 0.10, s * 0.50), (s * 0.90, s * 0.50)], fill=color, width=w)
    elif kind in ("chev_left", "chev_right"):
        wc = int(s * 0.11)
        if kind == "chev_left":
            pts = [(s * 0.62, s * 0.22), (s * 0.34, s * 0.50), (s * 0.62, s * 0.78)]
        else:
            pts = [(s * 0.38, s * 0.22), (s * 0.66, s * 0.50), (s * 0.38, s * 0.78)]
        d.line(pts, fill=color, width=wc, joint="curve")
    img = img.resize((size, size), RESAMPLE)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


class Tooltip:
    """カーソルを合わせると名前が出る、ふきだし(ふわっと出る)"""

    def __init__(self, widget, text, side="right"):
        self.widget, self.text, self.side = widget, text, side
        self.tip = None
        self._job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        try:
            self._job = self.widget.after(250, self._show)
        except tk.TclError:
            pass

    def _cancel(self):
        if self._job:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _show(self):
        self._job = None
        if self.tip:
            return
        try:
            tip = tk.Toplevel(self.widget)
            tip.wm_overrideredirect(True)
            tip.attributes("-topmost", True)
            tk.Label(tip, text=self.text, bg="#0b0d10", fg=TEXT, font=(FONT, 10, "bold"), padx=12, pady=6, bd=0,
                     highlightthickness=1, highlightbackground="#2a2e35").pack()
            tip.update_idletasks()
            w, h = tip.winfo_width(), tip.winfo_height()
            if self.side == "right":
                x = self.widget.winfo_rootx() + self.widget.winfo_width() + 8
                y = self.widget.winfo_rooty() + (self.widget.winfo_height() - h) // 2
            elif self.side == "down":
                x = self.widget.winfo_rootx() + (self.widget.winfo_width() - w) // 2
                y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
            else:  # 上に出す
                x = self.widget.winfo_rootx() + (self.widget.winfo_width() - w) // 2
                y = self.widget.winfo_rooty() - h - 6
            tip.geometry(f"+{max(0, x)}+{max(0, y)}")
            self.tip = tip
            if not STATE["perf"]:
                tip.attributes("-alpha", 0.0)
                tween(tip, 130, lambda t: tip.attributes("-alpha", t), lambda: _reset_alpha(tip))
        except tk.TclError:
            self.tip = None

    def _hide(self, _e=None):
        self._cancel()
        if self.tip:
            try:
                self.tip.destroy()
            except tk.TclError:
                pass
            self.tip = None


# ---------------------------------------------------------------- データ保存
def load_data():
    data = {
        "settings": {"v1": "", "v2": "", "default_version": "v1", "macro_dir": "",
                     "font": "", "performance": False, "new_version": "v2"},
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


# ---------------------------------------------------------------- AutoHotkey 検出
def find_ahk():
    """PCに入っているAutoHotkeyを探す。{'v1': [...], 'v2': [...]} を返す"""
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


def version_text(m):
    ver = m.get("version", "auto")
    if ver == "auto":
        return "AHK " + (detect_version(m["path"]) or "自動")
    return "AHK " + ver


# ---------------------------------------------------------------- ダイアログ
class NewMacroDialog(ctk.CTkToplevel):
    """ファイルがなくても、ここから .ahk を自動で作れるウィンドウ"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("新しいマクロをつくる")
        self.geometry("500x410")
        self.configure(fg_color=BG)
        self.transient(app)
        self.after(150, self.grab_set)

        self.var_name = ctk.StringVar()
        self.var_ver = ctk.StringVar(value=app.data["settings"].get("new_version", "v2"))
        self.var_group = ctk.StringVar()

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(20, 8))
        body.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(body, text="ファイルがなくても、ここから作れます", font=(FONT, 16, "bold"), text_color=TEXT
                     ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ctk.CTkLabel(body, text="名前", text_color=SUB, font=(FONT, 12)).grid(row=1, column=0, sticky="w", pady=8, padx=(0, 12))
        self.entry = ctk.CTkEntry(body, textvariable=self.var_name, fg_color=FIELD, border_width=0,
                                  placeholder_text="例: 連打")
        self.entry.grid(row=1, column=1, sticky="ew", pady=8)
        ctk.CTkLabel(body, text="AHKのバージョン", text_color=SUB, font=(FONT, 12)).grid(row=2, column=0, sticky="w", pady=8, padx=(0, 12))
        ctk.CTkOptionMenu(body, values=["v2", "v1"], variable=self.var_ver, fg_color=FIELD, button_color=FIELD
                          ).grid(row=2, column=1, sticky="w", pady=8)
        ctk.CTkLabel(body, text="グループ(任意)", text_color=SUB, font=(FONT, 12)).grid(row=3, column=0, sticky="w", pady=8, padx=(0, 12))
        ctk.CTkEntry(body, textvariable=self.var_group, fg_color=FIELD, border_width=0,
                     placeholder_text="例: Roblox").grid(row=3, column=1, sticky="ew", pady=8)
        ctk.CTkLabel(body, text="ファイル(.ahk)は、マクロの置き場所のフォルダに自動でつくります。\nつくったら、そのままコードの画面が開きます。",
                     text_color=SUB, font=(FONT, 12), justify="left", anchor="w"
                     ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=24, pady=(0, 20))
        ctk.CTkButton(btns, text="つくる", width=90, fg_color=GREEN, hover_color=GREEN_HOVER, text_color="#04210f",
                      font=(FONT, 14, "bold"), command=self._create).pack(side="right")
        ctk.CTkButton(btns, text="キャンセル", fg_color=FIELD, hover_color=CARD_HOVER, command=self.destroy
                      ).pack(side="right", padx=8)
        ctk.CTkButton(btns, text="📄 いまあるファイルを使う", fg_color="transparent", hover_color=CARD,
                      text_color=SUB, command=self._existing).pack(side="left")
        self.entry.bind("<Return>", lambda _e: self._create())
        self.after(250, self.entry.focus_set)
        fade_in(self)

    def _create(self):
        name = self.var_name.get().strip() or "新しいマクロ"
        ver = self.var_ver.get()
        self.app.data["settings"]["new_version"] = ver
        try:
            macro = self.app.create_macro_file(name, ver, self.var_group.get().strip())
        except Exception as e:
            messagebox.showerror(APP_NAME, f"ファイルを作れませんでした:\n{e}", parent=self)
            return
        self.destroy()
        self.app.navigate("detail", macro["id"])

    def _existing(self):
        self.destroy()
        MacroDialog(self.app)


class MacroDialog(ctk.CTkToplevel):
    """マクロの追加(いまあるファイル)・編集ウィンドウ"""

    def __init__(self, app, macro=None):
        super().__init__(app)
        self.app = app
        self.macro = macro
        self.title("マクロを編集" if macro else "いまあるファイルを登録")
        self.geometry("520x460")
        self.configure(fg_color=BG)
        self.transient(app)
        self.after(150, self.grab_set)

        m = macro or {}
        self.var_name = ctk.StringVar(value=m.get("name", ""))
        self.var_path = ctk.StringVar(value=m.get("path", ""))
        ver = m.get("version", "auto")
        self.var_ver = ctk.StringVar(value="自動" if ver == "auto" else ver)
        self.var_group = ctk.StringVar(value=m.get("group", ""))
        self.var_icon = ctk.StringVar(value=m.get("icon", ""))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)
        body.grid_columnconfigure(1, weight=1)

        self._row(body, 0, "名前", ctk.CTkEntry(body, textvariable=self.var_name, fg_color=FIELD, border_width=0))
        self._row(body, 1, "ファイル(.ahk)", ctk.CTkEntry(body, textvariable=self.var_path, fg_color=FIELD, border_width=0),
                  self._browse_file)
        self._row(body, 2, "AHKのバージョン", ctk.CTkOptionMenu(body, values=VERSION_CHOICES, variable=self.var_ver,
                                                              fg_color=FIELD, button_color=FIELD))
        self._row(body, 3, "グループ", ctk.CTkEntry(body, textvariable=self.var_group, fg_color=FIELD, border_width=0,
                                                 placeholder_text="例: Roblox"))
        self._row(body, 4, "アイコン(任意)", ctk.CTkEntry(body, textvariable=self.var_icon, fg_color=FIELD, border_width=0),
                  self._browse_icon)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=24, pady=(0, 20))
        ctk.CTkButton(btns, text="保存", fg_color=GREEN, hover_color=GREEN_HOVER, text_color="#04210f",
                      font=(FONT, 14, "bold"), command=self._save).pack(side="right")
        ctk.CTkButton(btns, text="キャンセル", fg_color=FIELD, hover_color=CARD_HOVER, command=self.destroy
                      ).pack(side="right", padx=8)
        if macro:
            ctk.CTkButton(btns, text="削除", fg_color=RED, hover_color=RED_HOVER, command=self._delete
                          ).pack(side="left")
        fade_in(self)

    def _row(self, parent, r, label, widget, browse=None):
        ctk.CTkLabel(parent, text=label, text_color=SUB, font=(FONT, 12)).grid(row=r, column=0, sticky="w", pady=8, padx=(0, 12))
        widget.grid(row=r, column=1, sticky="ew", pady=8)
        if browse:
            ctk.CTkButton(parent, text="選ぶ", width=56, fg_color=FIELD, hover_color=CARD_HOVER, command=browse
                          ).grid(row=r, column=2, padx=(8, 0))

    def _browse_file(self):
        p = filedialog.askopenfilename(title=".ahk を選ぶ", filetypes=[("AutoHotkey", "*.ahk"), ("すべて", "*.*")])
        if p:
            self.var_path.set(p)
            if not self.var_name.get():
                self.var_name.set(Path(p).stem)

    def _browse_icon(self):
        p = filedialog.askopenfilename(title="アイコン画像を選ぶ", filetypes=[("画像", "*.png *.jpg *.jpeg *.ico *.bmp")])
        if p:
            self.var_icon.set(p)

    def _save(self):
        name, path = self.var_name.get().strip(), self.var_path.get().strip()
        if not name or not path:
            messagebox.showwarning(APP_NAME, "名前とファイルを入れてください。", parent=self)
            return
        ver = self.var_ver.get()
        item = {
            "id": self.macro["id"] if self.macro else uuid.uuid4().hex,
            "name": name,
            "path": path,
            "version": "auto" if ver == "自動" else ver,
            "group": self.var_group.get().strip(),
            "icon": self.var_icon.get().strip(),
        }
        macros = self.app.data["macros"]
        if self.macro:
            macros[macros.index(self.macro)] = item
        else:
            macros.append(item)
        self.app.save_and_refresh()
        self.destroy()

    def _delete(self):
        path = self.macro["path"]
        if self.app.in_macro_dir(path):
            # 置き場所のフォルダの中のファイルは、ファイル自体を消さないと、また自動で出てきてしまう
            ok = messagebox.askyesno(
                APP_NAME,
                "このマクロのファイルを、置き場所のフォルダから消します。\nもとにもどせません。いいですか?",
                parent=self)
            if not ok:
                return
            self.app.stop(self.macro["id"])
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            except Exception as e:
                messagebox.showerror(APP_NAME, f"ファイルを消せませんでした:\n{e}", parent=self)
                return
        else:
            if not messagebox.askyesno(APP_NAME, "このマクロをリストから消しますか?\n(ファイル自体は消えません)", parent=self):
                return
            self.app.stop(self.macro["id"])
        self.app.data["macros"].remove(self.macro)
        self.app.save_and_refresh()
        self.destroy()


class SettingsDialog(ctk.CTkToplevel):
    """マクロの置き場所・AutoHotkeyの場所・フォント・パフォーマンスモード"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("設定")
        self.geometry("620x640")
        self.configure(fg_color=BG)
        self.transient(app)
        self.after(150, self.grab_set)

        s = app.data["settings"]
        found = find_ahk()
        self.var_v1 = ctk.StringVar(value=s.get("v1") or (found["v1"][0] if found["v1"] else ""))
        self.var_v2 = ctk.StringVar(value=s.get("v2") or (found["v2"][0] if found["v2"] else ""))
        self.var_def = ctk.StringVar(value=s.get("default_version", "v1"))
        self.var_dir = ctk.StringVar(value=str(app.macro_dir))
        self.var_font = ctk.StringVar(value=FONT)
        self.var_perf = ctk.BooleanVar(value=bool(s.get("performance")))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)
        body.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(body, text="マクロの置き場所", font=(FONT, 16, "bold"), text_color=TEXT
                     ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ctk.CTkLabel(body, text="フォルダ", text_color=SUB, font=(FONT, 12)).grid(row=1, column=0, sticky="w", pady=8, padx=(0, 12))
        ctk.CTkEntry(body, textvariable=self.var_dir, fg_color=FIELD, border_width=0).grid(row=1, column=1, sticky="ew", pady=8)
        ctk.CTkButton(body, text="選ぶ", width=56, fg_color=FIELD, hover_color=CARD_HOVER,
                      command=self._browse_dir).grid(row=1, column=2, padx=(8, 0))

        ctk.CTkLabel(body, text="AutoHotkey の場所", font=(FONT, 16, "bold"), text_color=TEXT
                     ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(18, 6))
        ctk.CTkLabel(body, text="空っぽなら、自動で探します。", text_color=SUB, font=(FONT, 12)
                     ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(0, 6))
        for r, (label, var) in enumerate([("v1 の exe", self.var_v1), ("v2 の exe", self.var_v2)], start=4):
            ctk.CTkLabel(body, text=label, text_color=SUB, font=(FONT, 12)).grid(row=r, column=0, sticky="w", pady=8, padx=(0, 12))
            ctk.CTkEntry(body, textvariable=var, fg_color=FIELD, border_width=0).grid(row=r, column=1, sticky="ew", pady=8)
            ctk.CTkButton(body, text="選ぶ", width=56, fg_color=FIELD, hover_color=CARD_HOVER,
                          command=lambda v=var: self._browse_exe(v)).grid(row=r, column=2, padx=(8, 0))
        ctk.CTkLabel(body, text="判定できないとき", text_color=SUB, font=(FONT, 12)).grid(row=6, column=0, sticky="w", pady=8)
        ctk.CTkOptionMenu(body, values=["v1", "v2"], variable=self.var_def, fg_color=FIELD, button_color=FIELD
                          ).grid(row=6, column=1, sticky="w", pady=8)

        ctk.CTkLabel(body, text="見た目と動き", font=(FONT, 16, "bold"), text_color=TEXT
                     ).grid(row=7, column=0, columnspan=3, sticky="w", pady=(18, 6))
        ctk.CTkLabel(body, text="フォント", text_color=SUB, font=(FONT, 12)).grid(row=8, column=0, sticky="w", pady=8, padx=(0, 12))
        ctk.CTkComboBox(body, values=self._font_choices(), variable=self.var_font, fg_color=FIELD, border_width=0,
                        button_color=FIELD, width=280).grid(row=8, column=1, sticky="w", pady=8)
        ctk.CTkLabel(body, text="リストから選ぶか、フォントの名前を入れます。「保存」で全体にすぐ反映されます。",
                     text_color=SUB, font=(FONT, 11), anchor="w").grid(row=9, column=0, columnspan=3, sticky="w")
        ctk.CTkSwitch(body, text="パフォーマンスモード", variable=self.var_perf, progress_color=GREEN,
                      font=(FONT, 13, "bold"), command=self._toggle_perf
                      ).grid(row=10, column=0, columnspan=3, sticky="w", pady=(16, 2))
        ctk.CTkLabel(body, text="アニメーションを全部止めて、パソコンへの負担を軽くします。スイッチを切りかえた瞬間に反映されます。",
                     text_color=SUB, font=(FONT, 11), anchor="w", justify="left", wraplength=540
                     ).grid(row=11, column=0, columnspan=3, sticky="w")

        ctk.CTkButton(self, text="保存", fg_color=GREEN, hover_color=GREEN_HOVER, text_color="#04210f",
                      font=(FONT, 14, "bold"), command=self._save).pack(side="right", padx=24, pady=(0, 20))
        fade_in(self)

    def _font_choices(self):
        try:
            installed = set(tkfont.families(self))
        except Exception:
            installed = set()
        choices = [f for f in FONT_CANDIDATES if f in installed]
        if FONT not in choices:
            choices.insert(0, FONT)
        return choices or [FONT]

    def _toggle_perf(self):
        self.app.set_performance(self.var_perf.get())

    def _browse_exe(self, var):
        p = filedialog.askopenfilename(title="AutoHotkey の exe を選ぶ", filetypes=[("exe", "*.exe")])
        if p:
            var.set(p)

    def _browse_dir(self):
        p = filedialog.askdirectory(title="マクロの置き場所を選ぶ")
        if p:
            self.var_dir.set(p)

    def _save(self):
        new_font = self.var_font.get().strip() or FONT_DEFAULT
        try:
            installed = set(tkfont.families(self))
        except Exception:
            installed = set()
        if installed and new_font not in installed:
            messagebox.showwarning(APP_NAME, f"「{new_font}」というフォントは、このパソコンに入っていません。", parent=self)
            return

        s = self.app.data["settings"]
        s["v1"], s["v2"], s["default_version"] = self.var_v1.get().strip(), self.var_v2.get().strip(), self.var_def.get()
        new_dir = self.var_dir.get().strip() or str(DEFAULT_MACRO_DIR)
        if norm(new_dir) != norm(self.app.macro_dir):
            self.app.change_macro_dir(new_dir)
        font_changed = new_font != FONT
        s["font"] = new_font
        save_data(self.app.data)
        self.destroy()
        if font_changed:
            self.app.after(60, self.app.apply_font)


# ---------------------------------------------------------------- 詳細画面(中身を見る・書きかえる)
class DetailPage(ctk.CTkFrame):
    """Modrinth のインスタンス画面のような、1つのマクロの詳細画面"""

    ENC_NAMES = {"utf-8-sig": "UTF-8(BOM付き)", "utf-8": "UTF-8", "cp932": "Shift_JIS(ANSI)"}

    def __init__(self, parent, app, macro_id):
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self.macro_id = macro_id
        self.dirty = False
        self.loaded = False
        self.loaded_path = None
        self.enc, self.crlf, self.was_ascii, self.original = "utf-8", False, True, ""
        self._check_job = None
        self.tab = None

        ctk.CTkButton(self, text="←  ライブラリにもどる", anchor="w", width=170, height=30, fg_color="transparent",
                      hover_color=CARD, text_color=SUB, font=(FONT, 13),
                      command=lambda: app.navigate("home")).pack(anchor="w", pady=(0, 8))

        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x")
        ctk.CTkFrame(self, height=1, fg_color=FIELD).pack(fill="x", pady=14)

        # タブ:コード / AIで作る / 日本語に翻訳
        tabs = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        tabs.pack(anchor="w")
        self.tab_btns = {}
        for i, (key, label) in enumerate([("code", "</>  コード"), ("ai", "✨ AIで作る"), ("translate", "🌐 日本語に翻訳")]):
            btn = ctk.CTkButton(tabs, text=label, height=34, corner_radius=10, fg_color="transparent",
                                hover_color=CARD_HOVER, text_color=SUB, font=(FONT, 13, "bold"), border_spacing=6,
                                command=lambda k=key: self.show_tab(k))
            btn.pack(side="left", padx=(6, 0 if i < 2 else 6), pady=6)
            self.tab_btns[key] = btn

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, pady=(12, 0))
        self.code_view = ctk.CTkFrame(self.body, fg_color="transparent")
        self.views = {
            "code": self.code_view,
            "ai": self._soon_view(
                "sparkle", "AIで作る は、いまは準備中です",
                "ここでは、「連打するマクロを作って」のように、\nふつうの文章を書くだけで、AIが .ahk を作ってくれるようになります。\n"
                "プログラムやエラーがわからなくても、だいじょうぶ!\nおたのしみに!"),
            "translate": self._soon_view(
                "globe", "日本語に翻訳 は、いまは準備中です",
                "ここでは、英語のエラーメッセージや .ahk のコードを、\n日本語でやさしく説明してくれるようになります。\n"
                "英語がわからなくても、なにがおきたのか、どう直せばいいのかがわかります。\nおたのしみに!"),
        }

        bar = ctk.CTkFrame(self.code_view, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 12))
        self.state_label = ctk.CTkLabel(bar, text="", font=(FONT, 12), text_color=SUB)
        self.state_label.pack(side="left")
        self.save_btn = ctk.CTkButton(bar, text="💾 保存", height=36, corner_radius=10, fg_color=GREEN,
                                      hover_color=GREEN_HOVER, text_color="#04210f", font=(FONT, 13, "bold"),
                                      command=self.save)
        self.save_btn.pack(side="right")
        ctk.CTkButton(bar, text="↩ もとにもどす", height=36, corner_radius=10, fg_color=FIELD, hover_color=CARD_HOVER,
                      font=(FONT, 13), command=self.revert).pack(side="right", padx=8)
        ctk.CTkButton(bar, text="📁 ファイルの場所", height=36, corner_radius=10, fg_color=FIELD,
                      hover_color=CARD_HOVER, font=(FONT, 13), command=self.open_location).pack(side="right")

        self.text = ctk.CTkTextbox(self.code_view, fg_color=EDITOR_BG, text_color=TEXT, font=("Consolas", 13),
                                   corner_radius=12, border_width=0, wrap="none", undo=True)
        self.text.pack(fill="both", expand=True)
        for seq in ("<KeyRelease>", "<<Paste>>", "<<Cut>>", "<<Undo>>", "<<Redo>>"):
            self.text.bind(seq, self._schedule_check)
        self.text.bind("<Control-s>", self._on_ctrl_s)

        self._fill_header()
        self.load_file()
        self.show_tab("code", animate=False)

    @property
    def macro(self):
        return self.app.get_macro(self.macro_id)

    # ---- タブ
    def _soon_view(self, icon_kind, title, message):
        """「まだできていません」を伝える画面"""
        outer = ctk.CTkFrame(self.body, fg_color="transparent")
        view = ctk.CTkFrame(outer, fg_color=CARD, corner_radius=16)
        view.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(view, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(inner, text="", image=make_icon(icon_kind, SUB, 72)).pack(pady=(0, 12))
        ctk.CTkLabel(inner, text=title, font=(FONT, 20, "bold"), text_color=TEXT).pack()
        ctk.CTkLabel(inner, text=message, font=(FONT, 13), text_color=SUB, justify="center").pack(pady=(8, 0))
        return outer

    def show_tab(self, name, animate=True):
        if name == self.tab:
            return
        first = self.tab is None
        self.tab = name
        for key, btn in self.tab_btns.items():
            sel = key == name
            btn.configure(fg_color=GREEN_BG if sel else "transparent", text_color=GREEN if sel else SUB,
                          hover_color=GREEN_BG if sel else CARD_HOVER)
        for view in self.views.values():
            view.place_forget()
        v = self.views[name]
        if animate and not first and not STATE["perf"]:
            v.place(x=56, y=0, relwidth=1, relheight=1)
            tween(v, 280, lambda t: v.place(x=int(56 * (1 - t)), y=0, relwidth=1, relheight=1),
                  lambda: v.place(x=0, y=0, relwidth=1, relheight=1))
        else:
            v.place(x=0, y=0, relwidth=1, relheight=1)

    # ---- 上の部分(アイコン・名前・プレイボタン)
    def _fill_header(self):
        for w in self.header.winfo_children():
            w.destroy()
        m = self.macro
        if not m:
            return
        app = self.app
        self.header.grid_columnconfigure(1, weight=1)
        app._tile(self.header, m, 64).grid(row=0, column=0, padx=(0, 14))

        info = ctk.CTkFrame(self.header, fg_color="transparent")
        info.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(info, text=m["name"], font=(FONT, 22, "bold"), text_color=TEXT, anchor="w").pack(anchor="w")
        parts = [version_text(m)]
        if m.get("group"):
            parts.append(m["group"])
        parts.append(os.path.basename(m["path"]))
        ctk.CTkLabel(info, text="  ・  ".join(parts), font=(FONT, 12), text_color=SUB, anchor="w").pack(anchor="w")

        btns = ctk.CTkFrame(self.header, fg_color="transparent")
        btns.grid(row=0, column=2, sticky="e")
        if m["id"] in app.procs:
            ctk.CTkButton(btns, text="■ ストップ", width=130, height=40, corner_radius=12, fg_color=RED,
                          hover_color=RED_HOVER, font=(FONT, 15, "bold"),
                          command=lambda: app.toggle(self.macro_id)).pack(side="left")
        else:
            ctk.CTkButton(btns, text="▷ プレイ", width=130, height=40, corner_radius=12, fg_color=GREEN,
                          hover_color=GREEN_HOVER, text_color="#04210f", font=(FONT, 15, "bold"),
                          command=lambda: app.toggle(self.macro_id)).pack(side="left")
        gear = ctk.CTkButton(btns, text="⚙", width=40, height=40, corner_radius=20, fg_color=FIELD,
                             hover_color=CARD_HOVER, font=(FONT, 18), command=lambda: MacroDialog(app, m))
        gear.pack(side="left", padx=(8, 0))
        Tooltip(gear, "名前やバージョンを変える", side="up")

    def update_run_state(self):
        self._fill_header()

    def on_macro_changed(self):
        """設定ダイアログで名前などが変わったとき"""
        m = self.macro
        self._fill_header()
        if m and m["path"] != self.loaded_path:
            self.load_file()

    # ---- ファイルを読む・保存する
    def load_file(self):
        m = self.macro
        path = m["path"] if m else ""
        self.loaded = False
        self.loaded_path = path
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        try:
            raw = Path(path).read_bytes()
        except Exception as e:
            self.text.insert("1.0", f"ファイルを読めませんでした。\n{path}\n\n{e}")
            self.text.configure(state="disabled")
            self.dirty = False
            self._update_state()
            return

        # 文字コードを見分ける(保存のときに同じ形で書きもどすため)
        if raw.startswith(b"\xef\xbb\xbf"):
            self.enc, text = "utf-8-sig", raw.decode("utf-8-sig", errors="replace")
        else:
            try:
                self.enc, text = "utf-8", raw.decode("utf-8")
            except UnicodeDecodeError:
                self.enc, text = "cp932", raw.decode("cp932", errors="replace")
        self.crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        self.was_ascii = text.isascii()

        self.text.insert("1.0", text)
        self.original = text
        self.dirty = False
        self.loaded = True
        try:
            self.text._textbox.edit_reset()
            self.text._textbox.edit_modified(False)
        except Exception:
            pass
        self._update_state()

    def save(self):
        if not self.loaded:
            return False
        m = self.macro
        if not m:
            return False
        text = self.text.get("1.0", "end-1c")
        out = text.replace("\n", "\r\n") if self.crlf else text
        enc = self.enc
        # 英数字だけだったファイルに日本語を足したときは、BOM付きにして文字化けを防ぐ
        if enc == "utf-8" and self.was_ascii and not text.isascii():
            enc = "utf-8-sig"
        try:
            data = out.encode(enc)
        except UnicodeEncodeError:
            ok = messagebox.askyesno(
                APP_NAME,
                "いまの文字コード(Shift_JIS)では保存できない文字が入っています。\nUTF-8(BOM付き)にして保存しますか?")
            if not ok:
                return False
            enc = "utf-8-sig"
            data = out.encode(enc)
        try:
            Path(m["path"]).write_bytes(data)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"保存できませんでした:\n{e}")
            return False
        self.enc, self.original, self.was_ascii = enc, text, text.isascii()
        self.dirty = False
        running = m["id"] in self.app.procs
        self._update_state("保存しました。" + ("動いているマクロは、いちどストップして、もう一度プレイすると新しい内容になります。" if running else ""))
        return True

    def revert(self):
        if self.dirty and not messagebox.askyesno(APP_NAME, "変更をすてて、最後に保存した状態にもどしますか?"):
            return
        self.load_file()

    def open_location(self):
        p = self.loaded_path
        if p and os.path.exists(p):
            try:
                subprocess.Popen(f'explorer /select,"{os.path.normpath(p)}"')
            except Exception as e:
                messagebox.showerror(APP_NAME, f"開けませんでした:\n{e}")

    def confirm_leave(self):
        """True なら、このページを離れてよい"""
        ans = messagebox.askyesnocancel(APP_NAME, "変更がまだ保存されていません。\n保存しますか?\n(「いいえ」だと変更をすてます)")
        if ans is None:
            return False
        if ans:
            return self.save()
        return True

    # ---- 変更のチェック
    def _on_ctrl_s(self, _e=None):
        self.save()
        return "break"

    def _schedule_check(self, _e=None):
        if self._check_job:
            self.after_cancel(self._check_job)
        self._check_job = self.after(60, self._check)

    def _check(self):
        self._check_job = None
        if not self.loaded:
            return
        dirty = self.text.get("1.0", "end-1c") != self.original
        if dirty != self.dirty:
            self.dirty = dirty
            self._update_state()

    def _update_state(self, msg=None):
        if not self.loaded:
            self.state_label.configure(text="ファイルを読めません", text_color=RED)
            return
        enc = self.ENC_NAMES.get(self.enc, self.enc)
        if msg:
            self.state_label.configure(text=msg, text_color=GREEN)
        elif self.dirty:
            self.state_label.configure(text=f"● 未保存の変更があります   ・   文字コード: {enc}", text_color=ORANGE)
        else:
            self.state_label.configure(text=f"変更なし   ・   文字コード: {enc}", text_color=SUB)


# ---------------------------------------------------------------- メインアプリ
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(APP_NAME)
        self.geometry("1100x720")
        self.minsize(760, 480)
        self.configure(fg_color=BG)

        self.data = load_data()
        STATE["perf"] = bool(self.data["settings"].get("performance"))
        self._init_font()

        self.procs = {}          # id -> Popen
        self.icon_cache = {}
        self.page = "home"
        self.detail = None
        self.history = [("home", None)]     # 「もどる/すすむ」用の履歴
        self.hist_idx = 0
        self._resize_job = None
        self._last_cols = 0
        self._cascade_jobs = []
        self._nav_sel = {}
        self._arrow_state = {}      # 矢印の状態をおぼえておく(同じなら、さわらない=ちらつかない)
        self._status_cache = None
        self._pulse_up = False
        self._xb1 = self._xb2 = False

        self.nav_icons = {
            (k, sel): make_icon(k, GREEN if sel else ICON_GRAY)
            for k in ("play", "compass") for sel in (True, False)
        }
        self.code_icon = make_icon("code", TEXT, 18)
        self.arrow_icons = {
            ("back", True): make_icon("chev_left", TEXT, 20), ("back", False): make_icon("chev_left", "#4a4f57", 20),
            ("fwd", True): make_icon("chev_right", TEXT, 20), ("fwd", False): make_icon("chev_right", "#4a4f57", 20),
        }
        self.nav_btns = {}

        self._build_topbar()
        self._build_sidebar()
        self._build_content()
        self.sync_folder()
        self._display("home", slide=False)
        self._update_nav_arrows()
        self._update_status()

        self.after(1000, self._poll)
        self.after(650, self._pulse)
        self.after(200, self._poll_mouse)
        self.bind_all("<Alt-Left>", lambda _e: self.go_history(-1))
        self.bind_all("<Alt-Right>", lambda _e: self.go_history(1))
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        fade_in(self, 220)

    # ---- フォント・パフォーマンスモード
    def _init_font(self):
        global FONT
        fam = self.data["settings"].get("font") or FONT_DEFAULT
        try:
            installed = set(tkfont.families(self))
        except Exception:
            installed = set()
        if installed and fam not in installed:
            fam = FONT_DEFAULT
        FONT = fam
        ctk.ThemeManager.theme["CTkFont"]["family"] = fam

    def apply_font(self):
        """フォントを変えて、画面を作りなおす"""
        global FONT
        if self.detail and self.detail.dirty and not self.detail.confirm_leave():
            return
        FONT = self.data["settings"].get("font") or FONT_DEFAULT
        ctk.ThemeManager.theme["CTkFont"]["family"] = FONT
        self.rebuild_ui()

    def rebuild_ui(self):
        name, macro_id = self.history[self.hist_idx]
        for w in (self.topbar, self.sidebar, self.content):
            w.destroy()
        self.detail = None
        self.page = "home"
        self.nav_btns, self._nav_sel = {}, {}
        self._arrow_state, self._status_cache = {}, None
        for job in self._cascade_jobs:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._cascade_jobs = []
        self._build_topbar()
        self._build_sidebar()
        self._build_content()
        if name == "detail" and not self.get_macro(macro_id):
            name, macro_id = "home", None
        self._display(name, macro_id, force=True, slide=False)
        self._update_nav_arrows()
        self._update_status()

    def set_performance(self, on):
        STATE["perf"] = bool(on)
        self.data["settings"]["performance"] = bool(on)
        save_data(self.data)
        for key, (btn, _kind) in self.nav_btns.items():
            btn.configure(fg_color=GREEN_BG if self._nav_sel.get(key) else "transparent")
        self._update_status()
        _reset_alpha(self)

    # ---- マクロの置き場所
    @property
    def macro_dir(self):
        return Path(self.data["settings"].get("macro_dir") or DEFAULT_MACRO_DIR)

    def in_macro_dir(self, path):
        return is_inside(path, self.macro_dir)

    def get_macro(self, macro_id):
        return next((m for m in self.data["macros"] if m["id"] == macro_id), None)

    def open_macro_dir(self):
        try:
            self.macro_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.macro_dir))  # エクスプローラーで開く(Windows)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"フォルダを開けませんでした:\n{e}")

    def create_macro_file(self, name, ver, group=""):
        """新しい .ahk をつくって、ライブラリに入れる"""
        folder = self.macro_dir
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
        text = TEMPLATES.get(ver, TEMPLATES["v2"]).replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8-sig"))      # 日本語のコメントが化けないように BOM付き
        macro = {
            "id": uuid.uuid4().hex,
            "name": name,
            "path": str(path),
            "version": ver,
            "group": group if gname else "",
            "icon": "",
        }
        self.data["macros"].append(macro)
        save_data(self.data)
        return macro

    def sync_folder(self):
        """置き場所のフォルダを見て、ライブラリを合わせる。変わったら True"""
        folder = self.macro_dir
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except Exception:
            return False
        changed = False

        # フォルダから消えたファイルは、ライブラリからも消す
        keep = []
        for m in self.data["macros"]:
            if self.in_macro_dir(m["path"]) and not os.path.exists(m["path"]):
                self.stop(m["id"])
                changed = True
            else:
                keep.append(m)
        self.data["macros"] = keep

        # 新しく入ったファイルを追加(サブフォルダの名前はグループになる)
        known = {norm(m["path"]) for m in self.data["macros"]}
        for p in sorted(folder.rglob("*.ahk")):
            if norm(p) in known:
                continue
            rel = p.relative_to(folder)
            self.data["macros"].append({
                "id": uuid.uuid4().hex,
                "name": p.stem,
                "path": str(p),
                "version": "auto",
                "group": rel.parts[0] if len(rel.parts) > 1 else "",
                "icon": "",
            })
            changed = True

        if changed:
            save_data(self.data)
        return changed

    def change_macro_dir(self, new_dir):
        old = self.macro_dir
        keep = []
        for m in self.data["macros"]:
            if is_inside(m["path"], old):
                self.stop(m["id"])
            else:
                keep.append(m)
        self.data["macros"] = keep
        self.data["settings"]["macro_dir"] = new_dir
        self.sync_folder()
        save_data(self.data)
        self.refresh()

    # ---- 画面づくり
    def _build_topbar(self):
        bar = self.topbar = ctk.CTkFrame(self, height=46, fg_color=SIDEBAR, corner_radius=0)
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)
        ctk.CTkLabel(bar, text="▷ AHK Launcher", font=(FONT, 16, "bold"), text_color=TEXT
                     ).pack(side="left", padx=(16, 14))

        self.back_btn = ctk.CTkButton(bar, text="", image=self.arrow_icons[("back", False)], width=34, height=34,
                                      corner_radius=17, fg_color="transparent", hover_color=CARD,
                                      command=lambda: self.go_history(-1))
        self.back_btn.pack(side="left", padx=2)
        self.fwd_btn = ctk.CTkButton(bar, text="", image=self.arrow_icons[("fwd", False)], width=34, height=34,
                                     corner_radius=17, fg_color="transparent", hover_color=CARD,
                                     command=lambda: self.go_history(1))
        self.fwd_btn.pack(side="left", padx=2)
        Tooltip(self.back_btn, "もどる", side="down")
        Tooltip(self.fwd_btn, "すすむ", side="down")
        self.crumb = ctk.CTkLabel(bar, text="", font=(FONT, 13), text_color=SUB, width=300, anchor="w")
        self.crumb.pack(side="left", padx=12)

        pill = ctk.CTkFrame(bar, fg_color="#181b20", corner_radius=14, border_width=1, border_color=FIELD)
        pill.pack(side="right", padx=16)
        self.status_dot = ctk.CTkLabel(pill, text="●", font=(FONT, 11), text_color=SUB)
        self.status_dot.pack(side="left", padx=(12, 4), pady=3)
        self.status = ctk.CTkLabel(pill, text="", font=(FONT, 12), text_color=SUB)
        self.status.pack(side="left", padx=(0, 12))

    def _build_sidebar(self):
        bar = self.sidebar = ctk.CTkFrame(self, width=64, fg_color=SIDEBAR, corner_radius=0)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)
        self._nav(bar, "home", "play", "ホーム")
        self._nav(bar, "explore", "compass", "マクロを探す")

        gear = ctk.CTkButton(bar, text="⚙", width=44, height=44, corner_radius=22, fg_color="transparent",
                             hover_color=CARD, text_color=ICON_GRAY, font=(FONT, 20),
                             command=lambda: SettingsDialog(self))
        gear.pack(side="bottom", pady=16)
        Tooltip(gear, "設定")

    def _nav(self, parent, key, kind, tip):
        btn = ctk.CTkButton(parent, text="", image=self.nav_icons[(kind, False)], width=44, height=44,
                            corner_radius=22, fg_color="transparent", hover_color=CARD,
                            command=lambda: self.navigate(key))
        btn.pack(pady=(16, 4) if not self.nav_btns else 4)
        Tooltip(btn, tip)
        self.nav_btns[key] = (btn, kind)

    def _build_content(self):
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True, padx=(24, 12), pady=(14, 18))
        self.home_page = ctk.CTkFrame(self.content, fg_color="transparent")
        self.explore_page = ctk.CTkFrame(self.content, fg_color="transparent")
        self._build_home(self.home_page)
        self._build_explore(self.explore_page)

    def _build_home(self, main):
        ctk.CTkLabel(main, text="ライブラリ", font=(FONT, 26, "bold"), text_color=TEXT, anchor="w").pack(fill="x")
        self.dir_label = ctk.CTkLabel(main, text="", font=(FONT, 11), text_color=SUB, anchor="w")
        self.dir_label.pack(fill="x")

        tools = ctk.CTkFrame(main, fg_color="transparent")
        tools.pack(fill="x", pady=14)
        self.var_search = ctk.StringVar()
        self.var_search.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(tools, textvariable=self.var_search, placeholder_text="🔍 検索", height=38, fg_color=CARD,
                     border_width=0, corner_radius=10).pack(side="left", fill="x", expand=True)
        self.var_group = ctk.StringVar(value=ALL_GROUPS)
        self.group_menu = ctk.CTkOptionMenu(tools, values=[ALL_GROUPS], variable=self.var_group, height=38,
                                            fg_color=CARD, button_color=CARD, button_hover_color=CARD_HOVER,
                                            command=lambda _: self.refresh())
        self.group_menu.pack(side="left", padx=8)
        ctk.CTkButton(tools, text="📁 フォルダを開く", height=38, fg_color=FIELD, hover_color=CARD_HOVER,
                      text_color=TEXT, font=(FONT, 13, "bold"), corner_radius=10,
                      command=self.open_macro_dir).pack(side="left", padx=(0, 8))
        ctk.CTkButton(tools, text="＋ 新しいマクロ", height=38, fg_color=GREEN, hover_color=GREEN_HOVER,
                      text_color="#04210f", font=(FONT, 14, "bold"), corner_radius=10,
                      command=lambda: NewMacroDialog(self)).pack(side="left")

        self.scroll = ctk.CTkScrollableFrame(main, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True)
        self.scroll.bind("<Configure>", self._on_resize)

    def _build_explore(self, page):
        ctk.CTkLabel(page, text="マクロを探す", font=(FONT, 26, "bold"), text_color=TEXT, anchor="w").pack(fill="x")
        box = ctk.CTkFrame(page, fg_color=CARD, corner_radius=16)
        box.pack(fill="both", expand=True, pady=18)
        inner = ctk.CTkFrame(box, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(inner, text="", image=make_icon("compass", SUB, 72)).pack(pady=(0, 12))
        ctk.CTkLabel(inner, text="いまは準備中です", font=(FONT, 20, "bold"), text_color=TEXT).pack()
        ctk.CTkLabel(inner, text="いつか、みんなが作ったマクロをここで見つけて、\nダウンロードして使えるようになります。\nおたのしみに!",
                     font=(FONT, 13), text_color=SUB, justify="center").pack(pady=(8, 0))

    # ---- ページの移動(もどる / すすむ つき)
    def _valid(self, state):
        name, macro_id = state
        return name != "detail" or self.get_macro(macro_id) is not None

    def navigate(self, name, macro_id=None, force=False):
        """新しいページへ行く。履歴にものこす"""
        state = (name, macro_id)
        if state == self.history[self.hist_idx]:
            return
        if not self._display(name, macro_id, force):
            return
        del self.history[self.hist_idx + 1:]
        self.history.append(state)
        if len(self.history) > 60:
            self.history.pop(0)
        self.hist_idx = len(self.history) - 1
        self._update_nav_arrows()

    def _target_index(self, step):
        i = self.hist_idx + step
        while 0 <= i < len(self.history) and not self._valid(self.history[i]):
            i += step
        return i if 0 <= i < len(self.history) else None

    def go_history(self, step):
        """step=-1 でもどる、+1 ですすむ"""
        if self.grab_current() is not None:      # 設定などのウィンドウが開いているときは動かさない
            return
        i = self._target_index(step)
        if i is None:
            return
        name, macro_id = self.history[i]
        if self._display(name, macro_id):
            self.hist_idx = i
            self._update_nav_arrows()

    def _update_nav_arrows(self):
        if not hasattr(self, "back_btn"):
            return
        for btn, step, key in ((self.back_btn, -1, "back"), (self.fwd_btn, 1, "fwd")):
            enabled = self._target_index(step) is not None
            if self._arrow_state.get(key) == enabled:
                continue
            self._arrow_state[key] = enabled
            btn.configure(state="normal" if enabled else "disabled", image=self.arrow_icons[(key, enabled)])

    def _display(self, name, macro_id=None, force=False, slide=True):
        """画面を切りかえる。切りかえられたら True"""
        # 詳細画面から出る(またはべつのマクロへ移る)とき、保存していない変更を聞く
        if self.page == "detail" and self.detail and (name != "detail" or macro_id != self.detail.macro_id):
            if not force and self.detail.dirty and not self.detail.confirm_leave():
                return False
            self.detail.destroy()
            self.detail = None
        if name == "detail" and self.detail is None:
            self.detail = DetailPage(self.content, self, macro_id)
        self.page = name

        for f in (self.home_page, self.explore_page, self.detail):
            if f:
                f.place_forget()
        target = {"home": self.home_page, "explore": self.explore_page, "detail": self.detail}[name]
        self._place(target, slide)

        # サイドバー(詳細画面のときも「ホーム」を光らせる)
        active = "home" if name == "detail" else name
        for key in self.nav_btns:
            self._set_nav(key, key == active)

        # 上のバーの、いまの場所
        if name == "detail":
            m = self.get_macro(macro_id)
            self.crumb.configure(text="ホーム  ›  " + (m["name"] if m else ""))
        else:
            self.crumb.configure(text="ホーム" if name == "home" else "マクロを探す")

        if name == "home":
            self.update_idletasks()
            self.refresh(animate=True)
        return True

    def _place(self, target, slide):
        """ページを出す(スッと右から入ってくる)"""
        if slide and not STATE["perf"]:
            target.place(x=64, y=0, relwidth=1, relheight=1)
            tween(target, 320, lambda t: target.place(x=int(64 * (1 - t)), y=0, relwidth=1, relheight=1),
                  lambda: target.place(x=0, y=0, relwidth=1, relheight=1))
        else:
            target.place(x=0, y=0, relwidth=1, relheight=1)

    def _set_nav(self, key, sel):
        if self._nav_sel.get(key) == sel:
            return
        self._nav_sel[key] = sel
        btn, kind = self.nav_btns[key]
        btn.configure(image=self.nav_icons[(kind, sel)])
        a, b = (SIDEBAR, GREEN_BG) if sel else (GREEN_BG, SIDEBAR)
        tween(btn, 170, lambda t: btn.configure(fg_color=lerp_hex(a, b, t)),
              lambda: btn.configure(fg_color=GREEN_BG if sel else "transparent"))

    def open_detail(self, macro_id):
        self.navigate("detail", macro_id)

    # ---- マウスのサイドボタン
    def _poll_mouse(self):
        """マウスの「戻る」「進む」ボタン(サイドボタン)で、もどる/すすむ(Windows)"""
        if os.name == "nt":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                b1 = bool(user32.GetAsyncKeyState(0x05) & 0x8000)   # 戻るボタン
                b2 = bool(user32.GetAsyncKeyState(0x06) & 0x8000)   # 進むボタン
                if self.focus_displayof() is not None:               # このアプリが前にあるときだけ
                    if b1 and not self._xb1:
                        self.go_history(-1)
                    if b2 and not self._xb2:
                        self.go_history(1)
                self._xb1, self._xb2 = b1, b2
            except Exception:
                pass
        self.after(40, self._poll_mouse)

    def _on_resize(self, _event):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(120, self._maybe_relayout)

    def _maybe_relayout(self):
        if self.page == "home" and self._columns() != self._last_cols:
            self.refresh()

    def _columns(self):
        w = self.scroll.winfo_width()
        if w < 50:
            w = 900
        return max(1, (w - 10) // 212)

    # ---- 上のバーの「実行中」
    def _update_status(self):
        if not hasattr(self, "status"):
            return
        n = len(self.procs)
        if self._status_cache == n:
            return
        self._status_cache = n
        try:
            self.status.configure(text=f"実行中 {n}件" if n else "実行中のマクロはありません",
                                  text_color=TEXT if n else SUB)
            self.status_dot.configure(text_color=GREEN if n else SUB)
        except tk.TclError:
            pass

    def _pulse(self):
        """実行中のとき、●がゆっくり光る"""
        try:
            if self.procs and not STATE["perf"]:
                a, b = (GREEN_DIM, GREEN) if self._pulse_up else (GREEN, GREEN_DIM)
                self._pulse_up = not self._pulse_up
                tween(self.status_dot, 600, lambda t: self.status_dot.configure(text_color=lerp_hex(a, b, t)))
        except tk.TclError:
            pass
        self.after(650, self._pulse)

    # ---- カード表示
    def refresh(self, animate=False):
        self._update_status()
        if self.page == "detail":
            if self.detail:
                self.detail.update_run_state()
            return
        if self.page != "home":
            return
        for job in self._cascade_jobs:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._cascade_jobs = []

        groups = sorted({m.get("group", "") for m in self.data["macros"] if m.get("group")})
        self.group_menu.configure(values=[ALL_GROUPS] + groups)
        if self.var_group.get() not in [ALL_GROUPS] + groups:
            self.var_group.set(ALL_GROUPS)
        self.dir_label.configure(text=f"置き場所: {self.macro_dir}")

        for w in self.scroll.winfo_children():
            w.destroy()

        q = self.var_search.get().strip().lower()
        g = self.var_group.get()
        items = [m for m in self.data["macros"]
                 if (not q or q in m["name"].lower()) and (g == ALL_GROUPS or m.get("group") == g)]
        items.sort(key=lambda m: m["name"].lower())

        cols = self._columns()
        self._last_cols = cols
        if not items:
            msg = ("マクロがまだありません。\n「＋ 新しいマクロ」で作るか、「📁 フォルダを開く」で開いたフォルダに .ahk を入れてね!"
                   if not self.data["macros"] else "見つかりませんでした。")
            ctk.CTkLabel(self.scroll, text=msg, text_color=SUB, font=(FONT, 15)).grid(row=0, column=0, pady=60, padx=20)

        cascade = animate and not STATE["perf"]
        delay = min(60, 700 // max(1, len(items)))
        size = None
        for i, m in enumerate(items):
            pos = dict(row=i // cols, column=i % cols, padx=6, pady=6, sticky="n")
            if cascade:
                # 場所(わく)を先にとっておいて、中のカードが下から順番にスッと上がってくる
                cell = tk.Frame(self.scroll, bg=BG, bd=0, highlightthickness=0)
                card = self._card(m, parent=cell)
                if size is None:
                    card.update_idletasks()
                    size = (card.winfo_reqwidth(), card.winfo_reqheight())
                cell.configure(width=size[0], height=size[1])
                cell.grid(**pos)
                self._cascade_jobs.append(self.after(i * delay, lambda c=card: self._reveal(c)))
            else:
                self._card(m).grid(**pos)

    @staticmethod
    def _reveal(card):
        def upd(t):
            card.place(x=0, y=int(56 * (1 - t)))
        try:
            tween(card, 380, upd, lambda: card.place(x=0, y=0))
        except tk.TclError:
            pass

    def _tile(self, parent, m, size=128):
        icon = m.get("icon")
        if icon and os.path.exists(icon):
            try:
                key = (icon, size)
                if key not in self.icon_cache:
                    img = Image.open(icon).convert("RGBA").resize((size, size))
                    self.icon_cache[key] = ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
                return ctk.CTkLabel(parent, text="", image=self.icon_cache[key], width=size, height=size)
            except Exception:
                pass
        color = TILE_COLORS[sum(map(ord, m["name"])) % len(TILE_COLORS)]
        return ctk.CTkLabel(parent, text=m["name"][:1].upper(), width=size, height=size, corner_radius=max(8, size // 9),
                            fg_color=color, text_color="white", font=(FONT, int(size * 0.41), "bold"))

    def _card(self, m, parent=None):
        running = m["id"] in self.procs
        card = ctk.CTkFrame(parent or self.scroll, width=200, fg_color=CARD, corner_radius=16)
        self._tile(card, m).pack(padx=12, pady=(12, 8))

        ctk.CTkLabel(card, text=m["name"], font=(FONT, 14, "bold"), text_color=TEXT, anchor="w", width=176
                     ).pack(padx=12)
        sub = version_text(m)
        if m.get("group"):
            sub += f" ・ {m['group']}"
        ctk.CTkLabel(card, text=sub, font=(FONT, 11), text_color=SUB, anchor="w", width=176).pack(padx=12)

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(8, 12))
        if running:
            ctk.CTkButton(row, text="■ ストップ", height=32, corner_radius=10, fg_color=RED, hover_color=RED_HOVER,
                          font=(FONT, 13, "bold"), command=lambda: self.stop(m["id"], refresh=True)
                          ).pack(side="left", fill="x", expand=True)
        else:
            ctk.CTkButton(row, text="▷ プレイ", height=32, corner_radius=10, fg_color=GREEN, hover_color=GREEN_HOVER,
                          text_color="#04210f", font=(FONT, 13, "bold"), command=lambda: self.start(m)
                          ).pack(side="left", fill="x", expand=True)
        code_btn = ctk.CTkButton(row, text="", image=self.code_icon, width=32, height=32, corner_radius=10,
                                 fg_color=FIELD, hover_color=CARD_HOVER,
                                 command=lambda: self.open_detail(m["id"]))
        code_btn.pack(side="left", padx=(6, 0))
        Tooltip(code_btn, "中身を見る・変える", side="up")
        more_btn = ctk.CTkButton(row, text="⋮", width=32, height=32, corner_radius=10, fg_color=FIELD,
                                 hover_color=CARD_HOVER, command=lambda: MacroDialog(self, m))
        more_btn.pack(side="left", padx=(6, 0))
        Tooltip(more_btn, "名前やバージョンを変える", side="up")
        return card

    # ---- 起動・停止
    def resolve_exe(self, ver):
        p = self.data["settings"].get(ver, "")
        if p and os.path.exists(p):
            return p
        found = find_ahk()[ver]
        return found[0] if found else None

    def start(self, m):
        path = m["path"]
        if not os.path.exists(path):
            messagebox.showerror(APP_NAME, f"ファイルが見つかりません:\n{path}")
            return
        ver = m.get("version", "auto")
        if ver == "auto":
            ver = detect_version(path) or self.data["settings"].get("default_version", "v1")
        exe = self.resolve_exe(ver)
        if not exe:
            messagebox.showerror(APP_NAME, f"AutoHotkey {ver} が見つかりません。\n左下の ⚙ 設定で exe を選んでください。")
            return
        try:
            self.procs[m["id"]] = subprocess.Popen([exe, "/force", path], cwd=os.path.dirname(path))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"起動できませんでした:\n{e}")
            return
        self._update_status()
        self.after(150, self.refresh)   # ボタンを押した直後に作りなおさないよう、少し待つ

    def stop(self, macro_id, refresh=False):
        proc = self.procs.pop(macro_id, None)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        self._update_status()
        if refresh:
            self.after(150, self.refresh)

    def toggle(self, macro_id):
        m = self.get_macro(macro_id)
        if not m:
            return
        if macro_id in self.procs:
            self.stop(macro_id, refresh=True)
        else:
            self.start(m)

    def _poll(self):
        changed = self.sync_folder()
        ended = [i for i, p in self.procs.items() if p.poll() is not None]
        for i in ended:
            del self.procs[i]
        # 詳細画面で見ているマクロがフォルダから消えたら、ホームにもどる
        if self.page == "detail" and self.detail and self.get_macro(self.detail.macro_id) is None:
            self.navigate("home", force=True)
        elif changed or ended:
            self.refresh()
        self._update_nav_arrows()
        self.after(1000, self._poll)

    def save_and_refresh(self):
        save_data(self.data)
        if self.page == "detail" and self.detail:
            if self.get_macro(self.detail.macro_id) is None:
                self.navigate("home", force=True)
            else:
                self.detail.on_macro_changed()
        else:
            self.refresh()

    def _on_close(self):
        if self.detail and self.detail.dirty and not self.detail.confirm_leave():
            return
        if self.procs:
            ans = messagebox.askyesnocancel(APP_NAME, "実行中のマクロも止めますか?\n(「いいえ」だと動いたまま閉じます)")
            if ans is None:
                return
            if ans:
                for i in list(self.procs):
                    self.stop(i)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
