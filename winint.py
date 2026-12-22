"""Windows とのつなぎ役:タスクトレイのアイコン、2つめを開かせない仕組み、パソコンをつけたときの自動起動。"""
import hashlib
import os
import sys
import threading

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "AHKLauncher"                     # installer.iss の [Registry] と同じ名前にする


# ---------------------------------------------------------------- 1つだけ開く
class SingleInstance:
    """もう開いているなら、そちらの画面を出してもらう(トレイにかくれているときも、これで出てくる)"""

    def __init__(self, data_dir):
        self._name = "AHKLauncher_Show_" + hashlib.md5(os.path.normcase(str(data_dir)).encode("utf-8")).hexdigest()[:12]
        self._h = None

    def acquire(self):
        """最初の1つなら True。もうあれば、画面を出す合図を送って False"""
        if os.name != "nt":
            return True
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.restype = wintypes.HANDLE
        k.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
        h = k.CreateEventW(None, False, False, self._name)
        if not h:
            return True                      # しくみが使えないときは、ふつうに開く
        if ctypes.get_last_error() == 183:   # ERROR_ALREADY_EXISTS
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
            k.SetEvent(wintypes.HANDLE(h))
            k.CloseHandle(wintypes.HANDLE(h))
            return False
        self._h = h
        return True

    def listen(self, callback):
        if not self._h:
            return

        def loop():
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32")
            while k.WaitForSingleObject(wintypes.HANDLE(self._h), 0xFFFFFFFF) == 0:
                try:
                    callback()
                except Exception:
                    pass
        threading.Thread(target=loop, daemon=True).start()


# ---------------------------------------------------------------- パソコンをつけたとき
def set_autostart(on, key=RUN_KEY):
    """いまの exe を、サインインしたときに(画面は出さずに)開くようにする"""
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        if on:
            cmd = f'"{sys.executable}" --tray'
            try:
                if winreg.QueryValueEx(k, RUN_NAME)[0] == cmd:
                    return
            except OSError:
                pass
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------- タスクトレイ
class Tray:
    """画面右下の小さなアイコン。pywebview の画面(WinForms)と同じ線(スレッド)で作る"""

    def __init__(self, form, title, icon_path, on_open, on_stop_all, on_quit):
        import clr
        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        import System
        import System.Windows.Forms as WF
        from System.Drawing import Icon
        self._form, self._WF, self._Action = form, WF, System.Action
        self._ni = None

        def later(fn):                       # 画面の線を止めないように、べつの線で動かす
            return lambda *_: threading.Thread(target=fn, daemon=True).start()

        def make():
            menu = WF.ContextMenuStrip()
            for text, fn in (("ひらく", on_open), ("ぜんぶ止める", on_stop_all), (None, None), ("終了", on_quit)):
                if text is None:
                    menu.Items.Add(WF.ToolStripSeparator())
                    continue
                item = WF.ToolStripMenuItem(text)
                item.Click += later(fn)
                menu.Items.Add(item)
            ni = WF.NotifyIcon()
            ni.Icon = Icon(icon_path)
            ni.Text = title
            ni.ContextMenuStrip = menu
            ni.MouseClick += lambda s, e: later(on_open)() if e.Button == WF.MouseButtons.Left else None
            ni.Visible = True
            self._ni = ni

        def on_closing(sender, args):        # パソコンを切るときは、かくれずに、ちゃんと閉じる
            if args.CloseReason == WF.CloseReason.WindowsShutDown:
                args.Cancel = False

        def setup():
            make()
            form.FormClosing += on_closing
        form.Invoke(self._Action(setup))

    def set_text(self, text):
        self._do(lambda: setattr(self._ni, "Text", text[:63]))

    def notify(self, title, text, error=False):
        icon = self._WF.ToolTipIcon.Error if error else self._WF.ToolTipIcon.Info
        self._do(lambda: self._ni.ShowBalloonTip(5000, title, (text or " ")[:240], icon))

    def dispose(self):
        def off():
            self._ni.Visible = False
            self._ni.Dispose()
        self._do(off)

    def _do(self, fn):
        if not self._ni:
            return
        try:
            self._form.BeginInvoke(self._Action(fn))
        except Exception:
            pass


def bring_to_front(form):
    """かくれている画面を出して、いちばん前にする"""
    import System
    import System.Windows.Forms as WF

    def go():
        form.Opacity = 1
        form.ShowInTaskbar = True
        form.Show()
        if form.WindowState == WF.FormWindowState.Minimized:
            form.WindowState = WF.FormWindowState.Normal
        form.Activate()
    form.Invoke(System.Action(go))
    try:
        import ctypes
        ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(form.Handle.ToInt64()))
    except Exception:
        pass
