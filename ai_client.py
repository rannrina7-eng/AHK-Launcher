"""AIで作る の裏方:キーの保護、AIへのお願い、返事からコードだけ取り出す。"""
import base64
import json
import os
import re
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-5-5"


# ---------- キーを、そのまま読めない形で保存する(Windows は DPAPI)
def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inp = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("dpapi")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def protect(text):
    raw = text.encode("utf-8")
    if os.name == "nt":
        try:
            return "dpapi:" + base64.b64encode(_dpapi(raw, True)).decode()
        except Exception:
            pass
    return "plain:" + base64.b64encode(raw).decode()


def unprotect(blob):
    try:
        kind, _, b64 = (blob or "").partition(":")
        raw = base64.b64decode(b64)
        if kind == "dpapi":
            raw = _dpapi(raw, False)
        elif kind != "plain":
            return ""
        return raw.decode("utf-8")
    except Exception:
        return ""


# ---------- 返事からコードだけ取り出す
def extract_code(text):
    m = re.search(r"```[A-Za-z0-9_+-]*[ \t]*\r?\n(.*?)```", text or "", re.S)
    return (m.group(1) if m else (text or "")).strip()


# ---------- AIにお願いする
def _system(version):
    if version == "v1":
        v = "AutoHotkey v1.1 の書き方(コマンド形式、:= と = の使い分けに注意)"
    else:
        v = "AutoHotkey v2 の書き方(関数形式、先頭に #Requires AutoHotkey v2.0)"
    return ("あなたは AutoHotkey の専門家です。ユーザーの依頼にあう .ahk ファイルの全文を、" + v +
            "で書いてください。返すのはコードだけ(``` で囲む)。説明文は書かず、必要な説明はコード内の ; コメントに日本語で書くこと。"
            "ゲームのチート、他人に害をあたえる動作、キー入力の盗み見は作らないでください。")


def generate(api_key, model, prompt, version, current_code="", url=API_URL, timeout=60):
    user = prompt.strip()
    if current_code.strip():
        user += "\n\n【いまのコード】\n" + current_code
    body = {"model": model or DEFAULT_MODEL, "max_tokens": 4000, "system": _system(version),
            "messages": [{"role": "user", "content": user}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "content-type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = {401: "APIキーがちがうようです。設定の「AI・翻訳」で、キーを入れなおしてね。",
               403: "このキーでは使えないようです。設定のキーを見直してね。",
               404: "モデルの名前がちがうようです。設定の「AI・翻訳」で見直してね。",
               429: "使いすぎです。回数の上限にたっしました。すこし待ってからやってね。"}.get(
            e.code, f"AIがエラーを返しました({e.code})。すこし待ってからやってね。")
        return {"ok": False, "code": "", "error": msg}
    except Exception:
        return {"ok": False, "code": "", "error": "AIにつながりません。インターネットを確かめてね。"}
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    code = extract_code(text)
    if not code:
        return {"ok": False, "code": "", "error": "AIの返事が空でした。もう一度ためしてね。"}
    return {"ok": True, "code": code, "error": ""}
