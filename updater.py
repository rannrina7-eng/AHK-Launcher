"""自動アップデートの裏方:GitHub の Releases を見る → ダウンロード → 安全かたしかめる → 入れかえ用バッチを作る。"""
import hashlib
import json
import re
import urllib.request
from urllib.parse import urlparse

ALLOWED_HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com", "github-releases.githubusercontent.com"}
REQUIRE_HTTPS = True
UA = "AHK-Launcher-Updater"


def valid_repo(s):
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", s or "")) and ".." not in s


def _ver(s):
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", (s or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def is_newer(latest, current):
    a, b = _ver(latest), _ver(current)
    return bool(a and b and a > b)


def host_ok(url):
    u = urlparse(url)
    if REQUIRE_HTTPS and u.scheme != "https":
        return False
    return u.scheme in ("http", "https") and (u.hostname or "") in ALLOWED_HOSTS


def _get(url, timeout=15, accept=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    return urllib.request.urlopen(req, timeout=timeout)


def check(repo, current, api_base="https://api.github.com"):
    out = {"ok": False, "available": False, "version": "", "asset_url": "", "page_url": "", "sha256": "", "notes": "", "error": ""}
    if not valid_repo(repo):
        out["error"] = "更新元の名前が正しくありません。(例: ユーザー名/リポジトリ名)"
        return out
    try:
        with _get(f"{api_base}/repos/{repo}/releases/latest", accept="application/vnd.github+json") as r:
            rel = json.loads(r.read().decode("utf-8"))
    except Exception:
        out["error"] = "新しい版を調べられませんでした。(インターネットか、更新元の名前を確かめてね)"
        return out
    out["ok"] = True
    ver = str(rel.get("tag_name", "")).lstrip("vV")
    out["version"], out["page_url"] = ver, str(rel.get("html_url", ""))
    out["notes"] = str(rel.get("body") or "").strip()[:5000]
    if not is_newer(ver, current):
        return out
    assets = rel.get("assets") or []
    exe = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
    if not exe:
        return out
    out["available"], out["asset_url"] = True, str(exe.get("browser_download_url", ""))
    dg = str(exe.get("digest") or "")
    if dg.startswith("sha256:") and re.fullmatch(r"[0-9a-fA-F]{64}", dg[7:]):
        out["sha256"] = dg[7:].lower()
    else:
        sa = next((a for a in assets if a.get("name") == exe["name"] + ".sha256"), None)
        if sa and host_ok(str(sa.get("browser_download_url", ""))):
            try:
                with _get(sa["browser_download_url"]) as r:
                    tok = r.read(512).decode("utf-8", "replace").split()
                if tok and re.fullmatch(r"[0-9a-fA-F]{64}", tok[0]):
                    out["sha256"] = tok[0].lower()
            except Exception:
                pass
    return out


def download(url, dest, sha256, progress=None):
    import os
    if not host_ok(url):
        return {"ok": False, "error": "安全ではない場所なので、ダウンロードしませんでした。"}
    if not re.fullmatch(r"[0-9a-fA-F]{64}", sha256 or ""):
        return {"ok": False, "error": "安全の確認用データ(SHA256)がないので、ダウンロードしませんでした。"}
    h = hashlib.sha256()
    try:
        with _get(url, timeout=30) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk); h.update(chunk); got += len(chunk)
                if progress and total:
                    progress(min(99, got * 100 // total))
    except Exception:
        try: os.remove(dest)
        except OSError: pass
        return {"ok": False, "error": "ダウンロードに失敗しました。"}
    if h.hexdigest() != sha256.lower():
        try: os.remove(dest)
        except OSError: pass
        return {"ok": False, "error": "ダウンロードしたファイルが、安全の確認に合いませんでした。入れかえません。"}
    if progress:
        progress(100)
    return {"ok": True, "error": ""}


def swap_script(new_exe, cur_exe, pid, log_path="update.log"):
    """アプリがおわるのを待って、exe を入れかえて、開きなおすバッチ。
    ・待つのは ping をつかう(画面のない所でも動く。timeout コマンドは、画面がないと すぐ失敗する)
    ・( ) の中で %変数% をつかわない(まとめて先に読まれて、数が増えなくなるため)
    ・何があったかを log に書く"""
    L = []
    a = L.append
    a("@echo off")
    a(f'set "LOG={log_path}"')
    a(f'echo [%date% %time%] start (pid={pid}) >> "%LOG%"')
    a("set n=0")
    a(":swap")
    a("set /a n+=1")
    a(f'move /y "{new_exe}" "{cur_exe}" >nul 2>&1')
    a("if not errorlevel 1 goto launch")
    a("if %n% GEQ 60 goto fail")
    a("ping -n 2 127.0.0.1 >nul")
    a("goto swap")
    a(":launch")
    a('echo [%date% %time%] replaced after %n% tries >> "%LOG%"')
    a("goto run")
    a(":fail")
    a('echo [%date% %time%] FAILED to replace (file stayed locked) >> "%LOG%"')
    a(":run")
    a("set _MEIPASS2=")
    a("set PYINSTALLER_RESET_ENVIRONMENT=1")
    a(f'start "" "{cur_exe}"')
    a('echo [%date% %time%] launched >> "%LOG%"')
    a('(goto) 2>nul & del "%~f0"')
    return "\r\n".join(L) + "\r\n"
