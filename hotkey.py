"""「ぜんぶ止める」のキーと、マクロごとの起動キー(どの画面にいても効く)。Windows の RegisterHotKey をつかう。"""
import os
import threading

MODS = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
NAMED = {"esc": 0x1B, "space": 0x20, "enter": 0x0D, "tab": 0x09, "pause": 0x13, "insert": 0x2D, "delete": 0x2E,
         "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26,
         "right": 0x27, "down": 0x28}


def parse(spec):
    """'Ctrl+Alt+F12' → (修飾キーの数字, キーの番号)。使えない書き方なら None。修飾キーは1つ以上ひつよう。"""
    parts = [p.strip().lower() for p in str(spec or "").split("+")]
    if len(parts) < 2 or any(not p for p in parts):
        return None
    mods = 0
    for p in parts[:-1]:
        if p not in MODS or mods & MODS[p]:
            return None
        mods |= MODS[p]
    key = parts[-1]
    if key in NAMED:
        vk = NAMED[key]
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    elif len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key.upper())
    else:
        return None
    return mods, vk


def normalize(spec):
    p = parse(spec)
    if not p:
        return ""
    names = {"alt": "Alt", "ctrl": "Ctrl", "control": "Ctrl", "shift": "Shift", "win": "Win"}
    parts = [x.strip() for x in spec.split("+")]
    mods = [names[x.lower()] for x in parts[:-1]]
    key = parts[-1]
    key = key.upper() if (len(key) == 1 or key.lower().startswith("f") and key[1:].isdigit()) else key.capitalize()
    return "+".join(mods + [key])


class MultiListener:
    """いくつかのキーを、まとめて見張る。押されたら callback(名前) を呼ぶ"""

    def __init__(self, callback):
        self._cb = callback
        self._thread = None
        self._tid = 0
        self.ok = {}                       # 名前 -> 登録できたか

    def set(self, specs):
        """{名前: 'Ctrl+Alt+F1'} を登録する(前のは、ぜんぶ外す)"""
        self.stop()
        keys = {n: parse(s) for n, s in specs.items()}
        self.ok = {n: False for n in keys}
        keys = {n: p for n, p in keys.items() if p}
        if not keys or os.name != "nt":
            return self.ok
        ready = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(keys, ready), daemon=True)
        self._thread.start()
        ready.wait(2)
        return self.ok

    def stop(self):
        t, tid = self._thread, self._tid
        self._thread, self._tid, self.ok = None, 0, {}
        if t and tid and os.name == "nt":
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(tid, 0x0012, 0, 0)   # WM_QUIT
                if t is not threading.current_thread():
                    t.join(1)
            except Exception:
                pass

    def _run(self, keys, ready):
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        msg = wintypes.MSG()
        u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)        # この線のメッセージ置き場をつくる
        self._tid = k.GetCurrentThreadId()
        ids, ok = {}, self.ok
        for n, (name, p) in enumerate(keys.items(), 1):
            if u.RegisterHotKey(None, n, p[0] | 0x4000, p[1]):   # 0x4000 = 押しっぱなしでくり返さない
                ids[n], ok[name] = name, True
        ready.set()
        if not ids:
            return
        try:
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312 and msg.wParam in ids:    # WM_HOTKEY
                    try:
                        self._cb(ids[msg.wParam])
                    except Exception:
                        pass
        finally:
            for n in ids:
                u.UnregisterHotKey(None, n)


class Listener:
    """キー1つだけの見張り(「ぜんぶ止める」用)"""

    def __init__(self, callback):
        self._multi = MultiListener(lambda _name: callback())

    @property
    def ok(self):
        return self._multi.ok.get("key", False)

    def start(self, spec):
        """登録する(前のは外す)。うまくいけば True。"""
        self._multi.set({"key": spec})
        return self.ok

    def stop(self):
        self._multi.stop()
