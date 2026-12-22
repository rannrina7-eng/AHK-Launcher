import hashlib, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import updater

PAYLOAD = b"MZ-fake-exe-bytes" * 100
SHA = hashlib.sha256(PAYLOAD).hexdigest()

@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(updater, "ALLOWED_HOSTS", {"127.0.0.1"})
    monkeypatch.setattr(updater, "REQUIRE_HTTPS", False)
    state = {"release": None}
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            base = f"http://127.0.0.1:{self.server.server_port}"
            if self.path.endswith("/releases/latest"):
                rel = state["release"]
                if rel is None:
                    self.send_response(404); self.end_headers(); return
                body = json.dumps(rel(base)).encode()
            elif self.path == "/a.exe": body = PAYLOAD
            elif self.path == "/a.exe.sha256": body = (SHA + "  a.exe\n").encode()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    state["base"] = f"http://127.0.0.1:{srv.server_port}"
    return state

def test_is_newer():
    assert updater.is_newer("v0.5.0", "0.4.0")
    assert updater.is_newer("0.10.0", "0.9.0")
    assert not updater.is_newer("0.4.0", "0.4.0")
    assert not updater.is_newer("0.3.9", "0.4.0")
    assert not updater.is_newer("abc", "0.4.0")

def test_valid_repo():
    assert updater.valid_repo("user/AHK-Launcher")
    for bad in ("../x", "a b/c", "https://github.com/a/b", "", "a/b/c", "a/"):
        assert not updater.valid_repo(bad)

def test_host_ok():
    assert updater.host_ok("https://github.com/a/b/releases/download/v1/x.exe")
    assert updater.host_ok("https://objects.githubusercontent.com/x")
    assert not updater.host_ok("http://github.com/x")
    assert not updater.host_ok("https://evil.example.com/x.exe")

def rel(base, ver="v0.5.0", digest=None, sha_asset=True, exe=True):
    assets = []
    if exe:
        a = {"name": "a.exe", "browser_download_url": base + "/a.exe"}
        if digest: a["digest"] = digest
        assets.append(a)
    if sha_asset:
        assets.append({"name": "a.exe.sha256", "browser_download_url": base + "/a.exe.sha256"})
    return {"tag_name": ver, "html_url": base + "/page", "assets": assets, "body": "## 新機能\n- 速くなった"}

def test_check_available_via_sha_asset(server):
    server["release"] = lambda b: rel(b)
    r = updater.check("u/r", "0.4.0", api_base=server["base"])
    assert r["ok"] and r["available"] and r["version"] == "0.5.0"
    assert r["sha256"] == SHA and r["asset_url"].endswith("/a.exe")
    assert "速くなった" in r["notes"]

def test_check_via_digest(server):
    server["release"] = lambda b: rel(b, digest="sha256:" + SHA, sha_asset=False)
    r = updater.check("u/r", "0.4.0", api_base=server["base"])
    assert r["available"] and r["sha256"] == SHA

def test_check_no_hash_and_same_version_and_no_exe_and_404(server):
    server["release"] = lambda b: rel(b, sha_asset=False)
    r = updater.check("u/r", "0.4.0", api_base=server["base"])
    assert r["available"] and r["sha256"] == ""
    server["release"] = lambda b: rel(b, ver="v0.4.0")
    assert not updater.check("u/r", "0.4.0", api_base=server["base"])["available"]
    server["release"] = lambda b: rel(b, exe=False)
    assert not updater.check("u/r", "0.4.0", api_base=server["base"])["available"]
    server["release"] = None
    r = updater.check("u/r", "0.4.0", api_base=server["base"])
    assert not r["ok"] and r["error"]
    assert not updater.check("../x", "0.4.0", api_base=server["base"])["ok"]

def test_download(server, tmp_path):
    dest = tmp_path / "new.exe"
    prog = []
    r = updater.download(server["base"] + "/a.exe", str(dest), SHA, progress=prog.append)
    assert r["ok"] and dest.read_bytes() == PAYLOAD and prog and prog[-1] == 100
    dest2 = tmp_path / "bad.exe"
    r = updater.download(server["base"] + "/a.exe", str(dest2), "0" * 64)
    assert not r["ok"] and not dest2.exists()
    r = updater.download(server["base"] + "/a.exe", str(dest2), "")
    assert not r["ok"] and not dest2.exists()
    r = updater.download("https://evil.example.com/a.exe", str(dest2), SHA)
    assert not r["ok"]

def test_swap_script():
    s = updater.swap_script(r"C:\d\new.exe", r"C:\App\AHK Launcher.exe", 1234)
    assert "1234" in s and r"C:\d\new.exe" in s and r"C:\App\AHK Launcher.exe" in s
    assert "move /y" in s.lower() and "start" in s.lower()
    assert "timeout" not in s.lower() and "ping -n" in s          # 画面のない所では timeout は失敗する
    assert "PYINSTALLER_RESET_ENVIRONMENT=1" in s and "set _MEIPASS2=" in s
    assert "\r\n" in s and "\r\r\n" not in s and s.endswith("\r\n")
    assert "update.log" in s
    # ( ) の中で %変数% を使わない(まとめて先に読まれてしまう)
    import re
    for block in re.findall(r"\(([^()]*)\)", s.replace("(goto)", "")):
        assert "%n%" not in block


# ---- 本物のバッチを動かす(Windows だけ)。アプリのかわりに、Windows の小さな exe をつかう
@pytest.mark.skipif(os.name != "nt", reason="Windows only")
@pytest.mark.parametrize("starts_ok", [True, False])
def test_swap_and_rollback_for_real(tmp_path, starts_ok):
    import shutil, subprocess, time
    from pathlib import Path
    sysd = Path(os.environ["SystemRoot"]) / "System32"
    d = tmp_path / "ためし フォルダ"; d.mkdir()
    cur, new, bak = d / "Fake App.exe", d / "Fake App.exe.new", d / "Fake App.exe.bak"
    log, ok, back, bat = d / "update.log", d / "ok.txt", d / "back.txt", d / "update.bat"
    shutil.copyfile(sysd / "HOSTNAME.EXE", cur); shutil.copyfile(cur, bak); shutil.copyfile(sysd / "whoami.exe", new)
    old_b, new_b = cur.read_bytes(), new.read_bytes()
    ok.write_text("stale")                                   # 前の回の印がのこっていても、だまされない
    s = updater.swap_script(str(new), str(cur), 1, str(log), str(ok), str(back), "9.9.9", wait=3)
    bat.write_bytes(s.encode("cp932"))
    p = subprocess.Popen(["cmd", "/c", str(bat)], creationflags=0x08000200, close_fds=True)
    if starts_ok:
        t = time.time()
        while time.time() - t < 10 and not (log.exists() and b"launched" in log.read_bytes()): time.sleep(.05)
        ok.write_text("9.9.9")
    p.wait(40)
    text = log.read_text("cp932")
    if starts_ok:
        assert "started OK" in text and cur.read_bytes() == new_b and bak.read_bytes() == old_b and not back.exists()
    else:
        assert "rolled back" in text and cur.read_bytes() == old_b and back.read_text().strip() == "9.9.9"
    assert not bat.exists()

def test_check_skips_setup_exe(server):
    def r(b):
        x = rel(b); x["assets"].insert(0, {"name": "AHK-Launcher_Setup.exe", "browser_download_url": b + "/setup.exe", "digest": "sha256:" + "0" * 64}); return x
    server["release"] = r
    got = updater.check("u/r", "0.4.0", api_base=server["base"])
    assert got["available"] and got["asset_url"].endswith("/a.exe") and got["sha256"] == SHA
