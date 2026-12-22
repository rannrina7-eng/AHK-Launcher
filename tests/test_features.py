import json, os, stat, sys, tempfile, time
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import ahk_launcher as A

FAKE = """#!/bin/sh
for last; do :; done
if grep -q BOOM "$last"; then echo "Error: bad line 3"; exit 2; fi
if grep -q QUIET "$last"; then exit 0; fi
sleep 30
"""
FAKE_PY = """import sys, time
t = open(sys.argv[-1], encoding="utf-8-sig").read()
if "BOOM" in t: print("Error: bad line 3"); sys.exit(2)
if "QUIET" not in t: time.sleep(5)
"""

@pytest.fixture
def api(tmp_path):
    if os.name == "nt":                                   # Windows は sh を動かせないので、.cmd から Python のにせものを呼ぶ
        (tmp_path / "fake.py").write_text(FAKE_PY)
        exe = tmp_path / "fake-ahk.cmd"
        exe.write_text(f'@"{sys.executable}" "{tmp_path / "fake.py"}" %*\n')
    else:
        exe = tmp_path / "fake-ahk"
        exe.write_text(FAKE); exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    a = A.Api()
    a.save_settings({"v2": str(exe), "v1": str(exe)})
    a._write_lnk = lambda lnk, *args: open(lnk, "w").write(json.dumps(args))
    yield a
    a._stop_all()

def new(api, text="F1::Click\n", name="テスト"):
    r = api.create_macro(name, "v2", "")
    m = api._get(r["id"])
    open(m["path"], "w", encoding="utf-8").write(text)
    return m

def wait(cond, sec=5):
    t = time.time()
    while time.time() - t < sec:
        if cond(): return True
        time.sleep(0.05)
    return False

# ---- バックアップ
def test_backup_on_save_and_restore(api):
    m = new(api, "v1\n")
    assert api.list_backups(m["id"])["items"] == []
    assert api.write_file(m["id"], "v2\n", "utf-8", False, True)["ok"]
    items = api.list_backups(m["id"])["items"]
    assert len(items) == 1
    assert api.read_backup(m["id"], items[0]["name"])["text"] == "v1\n"
    api.write_file(m["id"], "v2\n", "utf-8", False, True)          # 同じ中身 → 増えない
    assert len(api.list_backups(m["id"])["items"]) == 1
    api.write_file(m["id"], "v3\n", "utf-8", False, True)
    assert len(api.list_backups(m["id"])["items"]) == 2

def test_backup_limit_and_name_validation(api):
    m = new(api, "0\n")
    for i in range(1, 26):
        api.write_file(m["id"], f"{i}\n", "utf-8", False, True)
    assert len(api.list_backups(m["id"])["items"]) == A.MAX_BACKUPS
    assert not api.read_backup(m["id"], "../../data.json")["ok"]
    assert not api.read_backup(m["id"], "x.ahk")["ok"]
    api.delete_macro(m["id"])
    assert not (A.BACKUP_DIR / m["id"]).exists()

# ---- お気に入り・並び替え
def test_favorite_sort_added_lastrun(api):
    m = new(api)
    st = api.get_state()["macros"]
    mm = next(x for x in st if x["id"] == m["id"])
    assert mm["fav"] is False and mm["added"] > 0 and mm["last_run"] == 0
    api.set_favorite(m["id"], True)
    assert next(x for x in api.get_state()["macros"] if x["id"] == m["id"])["fav"] is True
    assert A.Api().get_state()["macros"] and next(x for x in A.Api().get_state()["macros"] if x["id"] == m["id"])["fav"]
    assert api.save_settings({"sort": "recent"})["ok"] and api.get_state()["settings"]["sort"] == "recent"
    api.save_settings({"sort": "nonsense"})
    assert api.get_state()["settings"]["sort"] == "recent"
    api.start(m["id"])
    assert next(x for x in api.get_state()["macros"] if x["id"] == m["id"])["last_run"] > 0

# ---- エラーを受け取る・ぜんぶ止める
def test_error_captured_and_cleared(api):
    m = new(api, "BOOM\n")
    assert api.start(m["id"])["ok"]
    assert wait(lambda: (api.get_state(), api._errors.get(m["id"]))[1])
    st = next(x for x in api.get_state()["macros"] if x["id"] == m["id"])
    assert "Error: bad line 3" in st["error"] and not st["running"]
    assert api.clear_error(m["id"])["ok"] and not api._errors
    api.start(m["id"])
    assert wait(lambda: (api.get_state(), api._errors.get(m["id"]))[1])
    api.write_file(m["id"], "F1::Click\n", "utf-8", False, True)
    api.start(m["id"])
    assert m["id"] not in api._errors

def test_quiet_exit_is_not_error_and_stop_is_not_error(api):
    m = new(api, "QUIET\n")
    api.start(m["id"]); assert wait(lambda: api.get_state()["running"] == 0)
    assert not api._errors
    m2 = new(api, "F1::Click\n", name="ながい")
    api.start(m2["id"]); assert api.get_state()["running"] == 1
    api.stop(m2["id"]); time.sleep(0.3); api.get_state()
    assert not api._errors

def test_stop_all(api):
    ms = [new(api, name=f"m{i}") for i in range(3)]
    for m in ms: api.start(m["id"])
    assert api.get_state()["running"] == 3
    r = api.stop_all()
    assert r["ok"] and r["count"] == 3
    assert wait(lambda: api.get_state()["running"] == 0)

def test_ai_fix_needs_error_and_key(api):
    m = new(api, "BOOM\n")
    assert not api.ai_fix(m["id"])["ok"]                 # エラーなし
    api.start(m["id"]); wait(lambda: (api.get_state(), api._errors.get(m["id"]))[1])
    api.save_ai_settings({"clear_key": True})
    r = api.ai_fix(m["id"])
    assert not r["ok"] and r.get("no_key")               # キーなし
    sent = {}
    import ai_client
    orig = ai_client.generate
    ai_client.generate = lambda key, model, prompt, ver, cur, **k: sent.update(p=prompt, cur=cur) or {"ok": True, "code": "X", "error": ""}
    try:
        api.save_ai_settings({"api_key": "sk-ant-abcdefgh"})
        r = api.ai_fix(m["id"])
    finally:
        ai_client.generate = orig
    assert r["ok"] and "Error: bad line 3" in sent["p"] and "BOOM" in sent["cur"]

# ---- ショートカット
def test_shortcut_on_off_rename_delete(api):
    m = new(api, name="れんだ")
    assert api.set_shortcut(m["id"], True)["ok"]
    lnk = m["shortcut_file"]
    assert lnk.endswith("れんだ.lnk") and os.path.exists(lnk)
    assert is_in(lnk, api._shortcut_dir())
    args = json.loads(open(lnk).read())
    assert f"--run {m['id']}" in args[1]
    assert next(x for x in api.get_state()["macros"] if x["id"] == m["id"])["shortcut"] is True
    api.update_macro(m["id"], {"name": "新しい名前", "path": m["path"], "version": "v2", "group": "", "icon": ""})
    assert not os.path.exists(lnk) and m["shortcut_file"].endswith("新しい名前.lnk") and os.path.exists(m["shortcut_file"])
    new_lnk = m["shortcut_file"]
    assert api.set_shortcut(m["id"], False)["ok"] and not os.path.exists(new_lnk)
    api.set_shortcut(m["id"], True)
    api.delete_macro(m["id"])
    assert not os.path.exists(new_lnk)

def is_in(p, d):
    return os.path.abspath(p).startswith(os.path.abspath(str(d)))

def test_create_with_shortcut_and_failure(api):
    r = api.create_macro("つくる", "v2", "", True)
    assert r["ok"] and api._get(r["id"])["shortcut"]
    def boom(*a): raise OSError("PowerShellがだめ")
    api._write_lnk = boom
    r = api.create_macro("だめ", "v2", "", True)
    assert r["ok"] and "PowerShellがだめ" in r["shortcut_error"]
    assert not api._get(r["id"])["shortcut"]

def test_run_headless(api):
    m = new(api)
    assert api.run_headless(m["id"])["ok"]
    assert not api.run_headless("nope")["ok"]
    assert api.get_state()["running"] == 0               # 画面のほうでは追わない

# ---- ホットキー設定
def test_hotkey_setting(api):
    assert api.get_state()["settings"]["stop_hotkey"] == "Ctrl+Alt+F12"
    assert not api.save_settings({"stop_hotkey": "F12"})["ok"]
    assert api.save_settings({"stop_hotkey": "ctrl+shift+f9"})["ok"]
    assert api.get_state()["settings"]["stop_hotkey"] == "Ctrl+Shift+F9"
    assert api.save_settings({"stop_hotkey": ""})["ok"]
    assert api.get_state()["settings"]["stop_hotkey"] == ""
