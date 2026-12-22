import io, json, os, sys, tempfile, zipfile
from datetime import datetime, timedelta
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import ahk_launcher as A, hotkey, pack, schedule

@pytest.fixture
def api(tmp_path):
    a = A.Api()
    a._data["macros"] = []
    a._data["settings"].update(stop_hotkey="Ctrl+Alt+F12")
    a._change_macro_dir(str(tmp_path / "macros"))
    return a

SCH = {"on": False, "time": "09:00", "days": [0]}

# ---- 時計
def test_schedule_clean():
    assert schedule.clean({"on": True, "time": "7:05", "days": [6, 0, 0]}) == {"on": True, "time": "07:05", "days": [0, 6]}
    for bad in (None, {}, {"time": "24:00", "days": [1]}, {"time": "9:60", "days": [1]}, {"time": "09:00", "days": [7]},
                {"time": "09:00", "days": ["1"]}, {"on": True, "time": "09:00", "days": []}):
        assert schedule.clean(bad) is None

def test_schedule_due():
    s = {"on": True, "time": "09:00", "days": [1]}                    # 2026-12-22 は火曜
    t = datetime(2026, 12, 22, 9, 0, 0); sec = timedelta(seconds=1)
    assert schedule.due(s, t - sec, t + sec)
    assert schedule.due(s, t - sec, t)
    assert not schedule.due(s, t, t + 3 * sec)                        # おなじ時刻で2回動かない
    assert not schedule.due(s, t - 3 * sec, t - sec)
    assert not schedule.due(s, t - timedelta(hours=2), t + timedelta(hours=1))   # スリープあけ
    assert not schedule.due({**s, "days": [2]}, t - sec, t + sec)
    assert not schedule.due({**s, "on": False}, t - sec, t + sec)
    assert not schedule.due(None, t - sec, t + sec)

def test_tick_starts_once_and_reports_failure(api, monkeypatch):
    mid = api.create_macro("朝", "v2")["id"]
    assert api.set_launch(mid, {"hotkey": "", "schedule": {"on": True, "time": "09:00", "days": [1]}})["ok"]
    t = datetime(2026, 12, 22, 9, 0, 0); got = []
    monkeypatch.setattr(api, "start", lambda i: got.append(i) or {"ok": False, "error": "だめ"})
    api._tick(t - timedelta(seconds=2), t + timedelta(seconds=1)); api._tick(t + timedelta(seconds=1), t + timedelta(seconds=4))
    assert got == [mid] and api._errors[mid] == "だめ"
    api._procs[mid] = type("P", (), {"poll": lambda s: None, "terminate": lambda s: None})()
    api._tick(t - timedelta(seconds=2), t + timedelta(seconds=1))
    assert got == [mid]                                               # もう動いていれば、なにもしない

# ---- 起動キー
def test_macro_hotkeys(api):
    a, b = api.create_macro("a")["id"], api.create_macro("b")["id"]
    assert api.set_launch(a, {"hotkey": "ctrl+alt+f1", "schedule": SCH})["ok"]
    st = {m["id"]: m for m in api.get_state()["macros"]}
    assert st[a]["hotkey"] == "Ctrl+Alt+F1" and st[a]["schedule"]["time"] == "09:00"
    assert "「a」" in api.set_launch(b, {"hotkey": "Alt+Ctrl+F1", "schedule": SCH})["error"]     # 順番がちがっても同じキー
    assert "ぜんぶ止める" in api.set_launch(b, {"hotkey": "Ctrl+Alt+F12", "schedule": SCH})["error"]
    assert not api.set_launch(b, {"hotkey": "F1", "schedule": SCH})["ok"]
    assert not api.set_launch(b, {"hotkey": "", "schedule": {"on": True, "time": "x", "days": [1]}})["ok"]
    assert not api.save_settings({"stop_hotkey": "Ctrl+Alt+F1"})["ok"]
    assert api.set_launch(a, {"hotkey": "", "schedule": SCH})["ok"] and api.save_settings({"stop_hotkey": ""})["ok"]

def test_toggle(api, monkeypatch):
    mid = api.create_macro("t")["id"]
    P = type("P", (), {"poll": lambda s: None, "terminate": lambda s: None})
    monkeypatch.setattr(api, "_launch", lambda m, capture: api._procs.update({m["id"]: P()}) or {"ok": True})
    api._toggle(mid); assert mid in api._procs
    assert api.start(mid)["ok"] and len(api._procs) == 1              # 二重に動かない
    api._toggle(mid); assert mid not in api._procs
    api._toggle("nope")

@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_multi_listener_real_registration():
    import ctypes, threading
    hit = []; ev = threading.Event()
    l = hotkey.MultiListener(lambda n: (hit.append(n), ev.set()))
    l2 = hotkey.MultiListener(lambda n: None)
    try:
        ok = l.set({"x": "Ctrl+Alt+Shift+F23", "y": "Ctrl+Alt+Shift+F22", "bad": "F1"})
        assert ok == {"x": True, "y": True, "bad": False}
        assert l2.set({"z": "Ctrl+Alt+Shift+F23"}) == {"z": False}    # とられているキー
        ctypes.windll.user32.PostThreadMessageW(l._tid, 0x0312, 2, 0)
        assert ev.wait(2) and hit == ["y"]
        l.stop()
        assert l2.set({"z": "Ctrl+Alt+Shift+F23"}) == {"z": True}
    finally:
        l.stop(); l2.stop()

# ---- 書き出しと読みこみ
def test_export_import_round_trip(api, tmp_path):
    a = api.create_macro("連打/まくろ", "v2", "Roblox")["id"]
    b = api.create_macro("二つめ", "v1")["id"]
    icon = tmp_path / "i.png"; icon.write_bytes(b"\x89PNGxx"); api._get(a)["icon"] = str(icon)
    raw = "MsgBox こんにちは\r\n".encode("cp932"); open(api._get(b)["path"], "wb").write(raw)
    api.set_launch(a, {"hotkey": "Ctrl+Alt+F3", "schedule": {"on": True, "time": "09:00", "days": [1]}})
    dest = tmp_path / "out"
    api._ask_file = lambda save_name="": str(dest) if save_name else str(dest) + ".zip"
    r = api.export_macros([a, b]); assert r["ok"] and r["count"] == 2 and r["file"] == "out.zip"
    p = api.import_pick()
    assert [i["name"] for i in p["items"]] == ["連打/まくろ", "二つめ"] and "こんにちは" in p["items"][1]["text"]
    before = len(api._data["macros"])
    assert api.import_apply([0, 1, 99, "x"])["count"] == 2
    new = api._data["macros"][before:]
    assert new[0]["group"] == "Roblox" and new[0]["version"] == "v2" and open(new[0]["icon"], "rb").read() == b"\x89PNGxx"
    assert open(new[1]["path"], "rb").read() == raw and new[1]["path"].endswith("(2).ahk")
    assert not new[0].get("hotkey") and not new[0].get("schedule")    # もらったマクロが、勝手に動きださない
    assert not api.import_apply([0])["ok"]                            # 1回だけ
    assert len(api.get_state()["macros"]) == before + 2               # 二重に登録されない

def zipped(tmp_path, files):
    p = tmp_path / "x.zip"
    with zipfile.ZipFile(p, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return str(p)

def test_import_hostile(api, tmp_path, monkeypatch):
    man = lambda ms: json.dumps({"format": pack.FORMAT, "macros": ms})
    evil = zipped(tmp_path, {"../../evil.ahk": "x", "manifest.json": man([{"file": "../../evil.ahk", "name": "..\\..\\evil", "group": "..", "version": "v9", "icon": "../../evil.ahk"}])})
    api._ask_file = lambda save_name="": evil
    assert api.import_pick()["ok"] and api.import_apply([0])["count"] == 1
    m = api._data["macros"][-1]
    assert A.is_inside(m["path"], api._macro_dir()) and os.path.dirname(m["path"]) == str(api._macro_dir())
    assert m["version"] == "auto" and m["icon"] == ""
    for bad in ({"manifest.json": "[]"}, {"manifest.json": man([])}, {"a.txt": "x"}, {"manifest.json": "{"},
                {"a.ahk": b"0" * (pack.MAX_AHK + 1)}, {f"{i}.ahk": "x" for i in range(pack.MAX_ITEMS + 1)}):
        f = zipped(tmp_path, bad); api._ask_file = lambda save_name="": f
        r = api.import_pick(); assert not r["ok"] and r["error"], bad.keys()
    (tmp_path / "n.zip").write_bytes(b"not zip"); api._ask_file = lambda save_name="": str(tmp_path / "n.zip")
    assert not api.import_pick()["ok"]
    (tmp_path / "一つ.ahk").write_text("F1::Click"); api._ask_file = lambda save_name="": str(tmp_path / "一つ.ahk")
    assert api.import_pick()["items"][0]["name"] == "一つ"
    api._ask_file = lambda save_name="": ""
    assert api.import_pick()["canceled"] and api.export_macros([m["id"]])["canceled"] and not api.export_macros([])["ok"]

# ---- AutoHotkey がないとき
def test_ahk_missing(api, monkeypatch, tmp_path):
    monkeypatch.setattr(A, "find_ahk", lambda: {"v1": [], "v2": []})
    assert api.recheck_ahk() == {"v1": False, "v2": False} and api.get_state()["ahk"] == {"v1": False, "v2": False}
    r = api.start(api.create_macro("x", "v2")["id"]); assert not r["ok"] and r["no_ahk"] == "v2"
    exe = tmp_path / "a.exe"; exe.write_text(""); api.save_settings({"v2": str(exe)})
    assert api.recheck_ahk()["v2"]

# ---- 裏で動く
class FakeTray:
    def __init__(self): self.msgs, self.gone = [], 0
    def notify(self, t, x, error=False): self.msgs.append((t, x, error))
    def dispose(self): self.gone += 1

def test_close_hides_and_quit_really_closes(api):
    hid = []; dead = []
    W = type("W", (), {"native": type("N", (), {"Hide": lambda s: hid.append(1)})(), "destroy": lambda s: dead.append(api._on_closing()),
                       "create_confirmation_dialog": lambda s, *a: False})
    api._window = W(); api._tray = FakeTray()
    assert api._on_closing() is False and api._on_closing() is False and len(hid) == 2
    assert len(api._tray.msgs) == 1                                   # お知らせは、はじめの1回だけ
    api._dirty = True; api._show_window = lambda: None
    api._quit_app(); assert not dead and not api._quitting            # 「閉じない」をえらんだ
    api._dirty = False; api._quit_app(); assert dead == [True]
    api._quitting = False; api._tray = None; assert api._on_closing() is True

@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_single_instance_and_autostart(tmp_path):
    import threading, winreg
    W = A.winint
    a, b, ev = W.SingleInstance(tmp_path), W.SingleInstance(tmp_path), threading.Event()
    assert a.acquire(); a.listen(ev.set)
    assert not b.acquire() and ev.wait(2) and W.SingleInstance(tmp_path / "other").acquire()
    key = r"Software\AHKLauncherTest"
    try:
        W.set_autostart(True, key); W.set_autostart(True, key)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            assert winreg.QueryValueEx(k, W.RUN_NAME)[0] == f'"{sys.executable}" --tray'
        W.set_autostart(False, key); W.set_autostart(False, key)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            assert winreg.QueryInfoKey(k)[1] == 0
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)

def test_autostart_needs_exe(api):
    assert not api.save_settings({"autostart": True})["ok"] and api.save_settings({"tray": False})["ok"]
    assert api.get_state()["settings"]["tray"] is False
    iss = open(os.path.join(os.path.dirname(A.__file__), "installer.iss"), encoding="utf-8-sig").read()
    assert f'ValueName: "{A.winint.RUN_NAME}"' in iss

def test_save_is_atomic(monkeypatch):
    A.save_data({"settings": {"font": "x"}, "macros": []})
    assert json.loads(A.DATA_FILE.read_text(encoding="utf-8"))["settings"]["font"] == "x" and not A.DATA_FILE.with_suffix(".tmp").exists()
