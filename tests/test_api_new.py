import json, os, sys, tempfile, threading, hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ahk_launcher as A, updater

def test_ai_key_never_in_state():
    api = A.Api()
    assert not api.get_ai_info()["has_key"]
    api.save_ai_settings({"api_key": "sk-ant-SECRET1234", "model": "m9"})
    info = api.get_ai_info()
    assert info["has_key"] and info["hint"] == "…1234" and info["model"] == "m9"
    assert "SECRET" not in json.dumps(api.get_state())
    assert "SECRET" not in json.dumps(info)
    assert "SECRET" not in A.DATA_FILE.read_text(encoding="utf-8")
    assert A.Api().get_ai_info()["has_key"]
    api.save_ai_settings({"clear_key": True})
    assert not api.get_ai_info()["has_key"]

def test_ai_generate_errors():
    api = A.Api()
    api.save_ai_settings({"clear_key": True})
    r = api.ai_generate("x", "連打")
    assert not r["ok"] and r.get("no_key") and "設定" in r["error"]
    api.save_ai_settings({"api_key": "sk-ant-abcdefgh"})
    r = api.ai_generate("x", "   ")
    assert not r["ok"] and "文章" in r["error"]

def test_update_repo_validation_and_none():
    api = A.Api()
    assert not api.save_settings({"update_repo": "../x"})["ok"]
    assert api.save_settings({"update_repo": ""})["ok"]
    assert api.get_state()["settings"]["update_repo"] == A.DEFAULT_UPDATE_REPO   # 空 → 初めの場所
    assert api.get_state()["update"]["state"] == "none"       # まだ調べていない

def test_empty_saved_repo_falls_back_to_default():
    A.save_data({"settings": {"update_repo": ""}, "macros": []})
    assert A.load_data()["settings"]["update_repo"] == A.DEFAULT_UPDATE_REPO

def test_check_update_and_install_guard(monkeypatch):
    payload = b"x" * 10
    sha = hashlib.sha256(payload).hexdigest()
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            b = f"http://127.0.0.1:{self.server.server_port}"
            if self.path.endswith("/releases/latest"):
                body = json.dumps({"tag_name": "v9.0.0", "html_url": "https://github.com/u/r/releases/tag/v9.0.0",
                    "body": "- ほげ", "assets": [{"name": "a.exe", "browser_download_url": b + "/a.exe", "digest": "sha256:" + sha}]}).encode()
            else:
                body = payload
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(updater, "ALLOWED_HOSTS", {"127.0.0.1"})
    monkeypatch.setattr(updater, "REQUIRE_HTTPS", False)
    orig = updater.check
    monkeypatch.setattr(updater, "check", lambda repo, cur: orig(repo, cur, api_base=f"http://127.0.0.1:{srv.server_port}"))
    api = A.Api()
    assert api.save_settings({"update_repo": "u/r"})["ok"]
    u = api.check_update()
    assert u["available"] and u["version"] == "9.0.0" and u["verified"]
    assert "9.0.0" in json.dumps(api.get_state()["update"])
    assert "ほげ" in api.get_state()["update"]["notes"]
    r = api.install_update()                      # ソース実行なので入れかえない
    assert not r["ok"] and r.get("page")
    # frozen を装って、入れかえ手順まで通す
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    exe = os.path.join(tempfile.mkdtemp(), "AHK Launcher.exe"); open(exe, "wb").write(b"old")
    monkeypatch.setattr(sys, "executable", exe)
    launched = []
    monkeypatch.setenv("_MEIPASS2", "C:\\temp\\_MEI1234")
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "x")
    monkeypatch.setattr(A.subprocess, "Popen", lambda *a, **k: launched.append((a, k)))
    done = threading.Event(); api._quit = done.set
    assert api.install_update()["ok"]
    assert done.wait(5)
    assert open(exe + ".new", "rb").read() == payload and launched
    assert api._data["settings"]["pending_notes"]["version"] == "9.0.0"
    env = launched[0][1]["env"]
    assert "_MEIPASS2" not in env and "_PYI_APPLICATION_HOME_DIR" not in env and env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    bat = (A.DATA_DIR / "update.bat").read_bytes()
    assert b"\r\n" in bat and b"\r\r\n" not in bat
    assert api.get_state()["update"]["state"] == "ready"

def test_whats_new_flow(monkeypatch):
    api = A.Api()
    assert api.get_state()["whats_new"] is None
    api._data["settings"]["pending_notes"] = {"version": A.APP_VERSION, "notes": "- 新機能だよ"}
    w = api.get_state()["whats_new"]
    assert w["version"] == A.APP_VERSION and "新機能" in w["notes"]
    assert api.ack_whats_new()["ok"] and api.get_state()["whats_new"] is None
    api._data["settings"]["pending_notes"] = {"version": "99.0.0", "notes": "x"}     # まだ入れかわっていない
    assert api.get_state()["whats_new"] is None and "pending_notes" in api._data["settings"]
    api._data["settings"]["pending_notes"] = {"version": "0.0.1", "notes": "x"}       # もっと新しい版になった
    assert api.get_state()["whats_new"] is None and "pending_notes" not in api._data["settings"]

def test_ai_providers_keep_separate_keys(monkeypatch):
    api = A.Api()
    api.save_ai_settings({"provider": "claude", "clear_key": True})
    api.save_ai_settings({"api_key": "sk-ant-CLAUDEKEY1"})
    api.save_ai_settings({"provider": "openai", "api_key": "sk-OPENAIKEY99", "model": "gpt-m"})
    api.save_ai_settings({"provider": "gemini"})
    info = api.get_ai_info()
    assert info["provider"] == "gemini" and not info["has_key"]
    by = {p["id"]: p for p in info["providers"]}
    assert by["claude"]["has_key"] and by["openai"]["has_key"] and not by["gemini"]["has_key"]
    assert by["openai"]["model"] == "gpt-m" and by["gemini"]["model"] == A.ai_client.PROVIDERS["gemini"]["model"]
    r = api.ai_explain("Error")
    assert not r["ok"] and r.get("no_key") and "Gemini" in r["error"]
    dump = A.DATA_FILE.read_text(encoding="utf-8") + json.dumps(api.get_state()) + json.dumps(info)
    assert "CLAUDEKEY" not in dump and "OPENAIKEY" not in dump
    seen = {}
    def fake(key, model, text, url=None, timeout=60, provider="claude"):
        seen.update(key=key, model=model, provider=provider, text=text); return {"ok": True, "text": "ok", "error": ""}
    monkeypatch.setattr(A.ai_client, "explain", fake)
    api.save_ai_settings({"provider": "openai"})
    assert api.ai_explain("Boom")["ok"]
    assert seen["provider"] == "openai" and seen["key"] == "sk-OPENAIKEY99" and seen["model"] == "gpt-m"
    api._errors["m1"] = "Line 3: Missing )"
    assert api.ai_explain_error("m1")["ok"] and "Missing )" in seen["text"]
    assert not api.ai_explain_error("none")["ok"]
    api.save_ai_settings({"provider": "claude", "clear_key": True})
    api.save_ai_settings({"provider": "openai", "clear_key": True})

def test_legacy_ai_key_counts_as_claude():
    api = A.Api()
    api._data["settings"]["ai_provider"] = "claude"
    api._data["settings"]["ai_keys"] = {}
    api._data["settings"]["ai_key"] = A.ai_client.protect("sk-ant-OLDSTYLE12")
    assert api.get_ai_info()["has_key"]
    api.save_ai_settings({"clear_key": True})
    assert not api.get_ai_info()["has_key"]

def test_rollback_flow(monkeypatch):
    A.DATA_DIR.mkdir(parents=True, exist_ok=True)
    api = A.Api()
    assert api.get_state()["rolled_back"] == ""
    api._data["settings"]["pending_notes"] = {"version": "99.0.0", "notes": "x"}; A.save_data(api._data)
    A.UPDATE_BACK.write_text("99.0.0\n")
    api = A.Api()
    assert api.get_state()["rolled_back"] == "99.0.0" and "pending_notes" not in api._data["settings"]
    r = {"ok": True, "available": True, "version": "99.0.0", "sha256": "a" * 64, "asset_url": "", "page_url": "", "notes": "", "error": ""}
    monkeypatch.setattr(updater, "check", lambda repo, cur: dict(r))
    assert not api.check_update()["available"]               # だめだった版は、自分からはすすめない
    assert api.check_update(True)["available"]               # 「いま調べる」なら出る
    r["version"] = "99.0.1"
    assert api.check_update()["available"]                   # その次の版は、ふつうに出る
    assert api.ack_rollback()["ok"] and not A.UPDATE_BACK.exists() and A.Api().get_state()["rolled_back"] == ""
    A.UPDATE_BACK.write_text("<b>x"); assert A.Api().get_state()["rolled_back"] == ""; A.UPDATE_BACK.unlink()

def test_boot_ok_writes_marker():
    assert A.Api().boot_ok()["ok"] and A.UPDATE_OK.read_text() == A.APP_VERSION

def test_no_swap_when_backup_fails(monkeypatch):
    api = A.Api()
    exe = os.path.join(tempfile.mkdtemp(), "AHK Launcher.exe"); open(exe, "wb").write(b"old")
    monkeypatch.setattr(sys, "executable", exe)
    def dl(url, dest, sha, progress=None): open(dest, "wb").write(b"new"); return {"ok": True, "error": ""}
    monkeypatch.setattr(updater, "download", dl)
    def boom(*a): raise OSError("disk full")
    monkeypatch.setattr(A.shutil, "copy2", boom)
    quits = []; api._quit = lambda: quits.append(1)
    api._do_update()
    assert api._update["state"] == "error" and "控え" in api._update["error"] and not quits
    assert open(exe, "rb").read() == b"old" and not os.path.exists(exe + ".new")

def test_installer_ids_match_app():
    iss = open(os.path.join(os.path.dirname(A.__file__), "installer.iss"), encoding="utf-8-sig").read()
    guid = A.UNINSTALL_KEY.split("\\")[-1][:-len("_is1")]
    assert "AppId={" + guid in iss and "AppMutex=" + A.MUTEX_NAME in iss

def test_shortcuts_move_to_installed_exe(monkeypatch):
    api = A.Api()
    d = api._shortcut_dir(); d.mkdir(parents=True, exist_ok=True)
    lnk = d / "x.lnk"; lnk.write_text("old")
    api._data["macros"] = [{"id": "m1", "name": "x", "path": "C:/m/x.ahk", "shortcut": True, "shortcut_file": str(lnk)},
                           {"id": "m2", "name": "y", "path": "C:/m/y.ahk"}]
    monkeypatch.setattr(sys, "frozen", True, raising=False); monkeypatch.setattr(sys, "executable", "C:/new/AHK Launcher.exe")
    calls = []; api._write_lnk = lambda *a: calls.append(a)
    api._sync_install(); api._sync_install()                 # 2回目は、もう直してあるので何もしない
    assert len(calls) == 1 and calls[0][1] == "C:/new/AHK Launcher.exe" and calls[0][2] == "--run m1"
    assert not api._is_installed()
