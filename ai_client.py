"""AIで作る の裏方:キーの保護、AIへのお願い、返事からコードだけ取り出す。"""
import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-5-5"

# つかえるAIサービス(モデル名は設定で自由に変えられる)
PROVIDERS = {
    "claude": {"label": "Claude(Anthropic)", "model": DEFAULT_MODEL, "url": API_URL,
               "key_hint": "sk-ant-…", "site": "console.anthropic.com"},
    "openai": {"label": "ChatGPT(OpenAI)", "model": "gpt-5.4-mini",
               "url": "https://api.openai.com/v1/chat/completions", "key_hint": "sk-…", "site": "platform.openai.com"},
    "gemini": {"label": "Gemini(Google)", "model": "gemini-3.6-flash",
               "url": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
               "key_hint": "AIza…", "site": "aistudio.google.com"},
}
DEFAULT_PROVIDER = "claude"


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


EXPLAIN_SYSTEM = (
    "あなたは AutoHotkey にくわしい、やさしい先生です。相手は小学生でもわかるくらいの、プログラム初心者です。"
    "次に貼られた文章(AutoHotkey のコード、または英語のエラーメッセージ)を、やさしい日本語で説明してください。"
    "むずかしい言葉は使わず、使うときは かんたんに言いかえてください。漢字は使ってかまいません。"
    "【エラーの場合】1) 何がおきたか 2) なぜおきたか 3) どう直せばいいか(直したコードの例があれば ``` で囲んで)の順に書く。"
    "【コードの場合】1) 全体で何をするコードか 2) 大事な行の意味 3) 気をつけること、の順に書く。"
    "見出しは「■」を使い、Markdown の記号(# や **)は使わないでください。")

_ERR_MSG = {
    400: "キーか、モデルの名前がちがうようです。設定の「AI・翻訳」で見直してね。",
    401: "APIキーがちがうようです。設定の「AI・翻訳」で、キーを入れなおしてね。",
    403: "このキーでは使えないようです。設定のキーを見直してね。",
    404: "モデルの名前がちがうようです。設定の「AI・翻訳」で見直してね。",
    429: "使いすぎです。回数の上限にたっしました。すこし待ってからやってね。",
}


def _post(provider, api_key, model, system, user, url=None, timeout=60, max_tokens=4000):
    """AIに1回おねがいして、(文章, エラー文) を返す"""
    provider = provider if provider in PROVIDERS else DEFAULT_PROVIDER
    cfg = PROVIDERS[provider]
    model = model or cfg["model"]
    target = url or cfg["url"].replace("{model}", urllib.parse.quote(model, safe=""))
    if provider == "claude":
        body = {"model": model, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
    elif provider == "openai":
        body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"authorization": "Bearer " + api_key}
    else:  # gemini
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}]}
        headers = {"x-goog-api-key": api_key}
    headers["content-type"] = "application/json"
    req = urllib.request.Request(target, data=json.dumps(body).encode("utf-8"), method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return "", _ERR_MSG.get(e.code, f"AIがエラーを返しました({e.code})。すこし待ってからやってね。")
    except Exception:
        return "", "AIにつながりません。インターネットを確かめてね。"
    try:
        if provider == "claude":
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        elif provider == "openai":
            text = data["choices"][0]["message"].get("content") or ""
        else:
            cand = (data.get("candidates") or [{}])[0]
            text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []) if not p.get("thought"))
    except Exception:
        text = ""
    return text, ""


def generate(api_key, model, prompt, version, current_code="", url=None, timeout=60, provider="claude"):
    user = prompt.strip()
    if current_code.strip():
        user += "\n\n【いまのコード】\n" + current_code
    text, err = _post(provider, api_key, model, _system(version), user, url, timeout)
    if err:
        return {"ok": False, "code": "", "error": err}
    code = extract_code(text)
    if not code:
        return {"ok": False, "code": "", "error": "AIの返事が空でした。もう一度ためしてね。"}
    return {"ok": True, "code": code, "error": ""}


def explain(api_key, model, text, url=None, timeout=60, provider="claude"):
    """コードやエラーを、やさしい日本語で説明してもらう(返事は、そのまま文章)"""
    text = (text or "").strip()[:20000]
    if not text:
        return {"ok": False, "text": "", "error": "説明してほしい文章を、はりつけてね。"}
    out, err = _post(provider, api_key, model, EXPLAIN_SYSTEM, "【説明してほしい文章】\n" + text, url, timeout, max_tokens=3000)
    if err:
        return {"ok": False, "text": "", "error": err}
    if not out.strip():
        return {"ok": False, "text": "", "error": "AIの返事が空でした。もう一度ためしてね。"}
    return {"ok": True, "text": out.strip(), "error": ""}
