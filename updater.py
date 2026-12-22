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
    # Releases には、はじめて入れる人用の「Setup」ものっている。入れかえに使うのは、アプリ本体のほうだけ
    exe = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")
                and "setup" not in str(a.get("name", "")).lower()), None)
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


def swap_script(new_exe, cur_exe, pid, log_path="update.log", ok_path="", rollback_path="", version="", wait=90):
    """アプリがおわるのを待って、exe を入れかえて、開きなおすバッチ。
    新しい版が ok_path を書かなければ「起動できなかった」とみて、控え(cur_exe + ".bak")にもどす。
    ・待つのは ping をつかう(画面のない所でも動く。timeout コマンドは、画面がないと すぐ失敗する)
    ・( ) の中で %変数% をつかわない(まとめて先に読まれて、数が増えなくなるため)
    ・何があったかを log に書く"""
    L = []
    a = L.append
    a("@echo off")
    a(f'set "LOG={log_path}"')
    a(f'set "CUR={cur_exe}"')
    a(f'set "BAK={cur_exe}.bak"')
    a(f'set "OK={ok_path}"')
    a(f'set "BACK={rollback_path}"')
    a(f'echo [%date% %time%] start (pid={pid}) >> "%LOG%"')
    a('if defined OK del "%OK%" >nul 2>&1')
    a("set n=0")
    a(":swap")
    a("set /a n+=1")
    a(f'move /y "{new_exe}" "%CUR%" >nul 2>&1')
    a("if not errorlevel 1 goto launch")
    a("if %n% GEQ 60 goto fail")
    a("ping -n 2 127.0.0.1 >nul")
    a("goto swap")
    a(":launch")
    a('echo [%date% %time%] replaced after %n% tries >> "%LOG%"')
    a("set _MEIPASS2=")
    a("set PYINSTALLER_RESET_ENVIRONMENT=1")
    a('start "" "%CUR%"')
    a('echo [%date% %time%] launched >> "%LOG%"')
    a("if not defined OK goto end")
    a('if not exist "%BAK%" goto end')
    # ---- 新しい版が、ちゃんと画面を出せたか見る
    a("set k=0")
    a(":watch")
    a('if exist "%OK%" goto good')
    a(f"if %k% GEQ {int(wait)} goto rollback")
    a("set /a k+=1")
    a("ping -n 2 127.0.0.1 >nul")
    a("goto watch")
    a(":good")
    a('echo [%date% %time%] new version started OK >> "%LOG%"')
    a("goto end")
    # ---- 起動できなかった → 動きかけの新しい版(この exe だけ)をとじて、控えにもどす
    a(":rollback")
    a('echo [%date% %time%] new version did not start, rolling back >> "%LOG%"')
    a('powershell -NoProfile -NonInteractive -Command "Get-Process | Where-Object { $_.Path -eq $env:CUR } | Stop-Process -Force" >nul 2>&1')
    a("set n=0")
    a(":restore")
    a("set /a n+=1")
    a('move /y "%BAK%" "%CUR%" >nul 2>&1')
    a("if not errorlevel 1 goto restored")
    a("if %n% GEQ 30 goto restorefail")
    a("ping -n 2 127.0.0.1 >nul")
    a("goto restore")
    a(":restored")
    a(f'>"%BACK%" echo {version}')
    a('echo [%date% %time%] rolled back to previous version >> "%LOG%"')
    a("goto reopen")
    a(":restorefail")
    a('echo [%date% %time%] FAILED to roll back (file stayed locked) >> "%LOG%"')
    a("goto end")
    a(":fail")
    a('echo [%date% %time%] FAILED to replace (file stayed locked) >> "%LOG%"')
    a(":reopen")
    a("set _MEIPASS2=")
    a("set PYINSTALLER_RESET_ENVIRONMENT=1")
    a('start "" "%CUR%"')
    a(":end")
    a('(goto) 2>nul & del "%~f0"')
    return "\r\n".join(L) + "\r\n"
