import json, sys, threading, os
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ai_client

def serve(status, body):
    seen = {}
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            seen["body"] = json.loads(self.rfile.read(n))
            seen["headers"] = dict(self.headers)
            self.send_response(status); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(body).encode())
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, seen, f"http://127.0.0.1:{srv.server_port}/v1/messages"

def test_protect_roundtrip():
    blob = ai_client.protect("sk-abc")
    assert "sk-abc" not in blob
    assert ai_client.unprotect(blob) == "sk-abc"
    assert ai_client.unprotect("garbage") == ""
    assert ai_client.unprotect("") == ""

def test_extract_code():
    assert ai_client.extract_code("```ahk\nMsgBox\n```") == "MsgBox"
    assert ai_client.extract_code("はい、これです:\n```autohotkey\nF1::Click\n```\nおわり") == "F1::Click"
    assert ai_client.extract_code("  MsgBox  ") == "MsgBox"

def test_generate_ok():
    srv, seen, url = serve(200, {"content": [{"type": "text", "text": "```ahk\nF1::Click\n```"}]})
    r = ai_client.generate("sk-x", "m1", "連打して", "v2", "", url=url)
    assert r["ok"] and r["code"] == "F1::Click"
    assert seen["body"]["model"] == "m1"
    assert "v2" in json.dumps(seen["body"], ensure_ascii=False) and "連打して" in json.dumps(seen["body"], ensure_ascii=False)
    assert {k.lower(): v for k, v in seen["headers"].items()}.get("x-api-key") == "sk-x"

def test_generate_errors():
    for status, word in ((401, "キー"), (429, "回数")):
        srv, _, url = serve(status, {"error": {"message": "x"}})
        r = ai_client.generate("k", "m", "p", "v1", "", url=url)
        assert not r["ok"] and word in r["error"]
    srv, _, url = serve(200, {"content": []})
    r = ai_client.generate("k", "m", "p", "v1", "", url=url)
    assert not r["ok"] and "空" in r["error"]
    r = ai_client.generate("k", "m", "p", "v1", "", url="http://127.0.0.1:1/x")
    assert not r["ok"] and "つながりません" in r["error"]

def test_openai_format():
    srv, seen, url = serve(200, {"choices": [{"message": {"content": "```ahk\nF2::Send a\n```"}}]})
    r = ai_client.generate("sk-oa", "gpt-x", "aを送って", "v2", "", url=url, provider="openai")
    assert r["ok"] and r["code"] == "F2::Send a"
    assert {k.lower(): v for k, v in seen["headers"].items()}.get("authorization") == "Bearer sk-oa"
    msgs = seen["body"]["messages"]
    assert seen["body"]["model"] == "gpt-x" and msgs[0]["role"] == "system" and "aを送って" in msgs[1]["content"]

def test_gemini_format():
    srv, seen, url = serve(200, {"candidates": [{"content": {"parts": [{"text": "```ahk\nF3::Click\n```"}]}}]})
    r = ai_client.generate("AIza-x", "gemini-x", "クリック", "v2", "", url=url, provider="gemini")
    assert r["ok"] and r["code"] == "F3::Click"
    assert {k.lower(): v for k, v in seen["headers"].items()}.get("x-goog-api-key") == "AIza-x"
    b = seen["body"]
    assert "AutoHotkey" in b["systemInstruction"]["parts"][0]["text"] and "クリック" in b["contents"][0]["parts"][0]["text"]

def test_gemini_default_url_uses_model():
    assert "gemini-x:generateContent" in ai_client.PROVIDERS["gemini"]["url"].replace("{model}", "gemini-x")

def test_openai_gemini_errors():
    for prov, body in (("openai", {"choices": []}), ("gemini", {"candidates": []})):
        srv, _, url = serve(200, body)
        r = ai_client.generate("k", "m", "p", "v1", "", url=url, provider=prov)
        assert not r["ok"] and "空" in r["error"]
    srv, _, url = serve(400, {})
    assert "キー" in ai_client.generate("k", "m", "p", "v1", "", url=url, provider="gemini")["error"]

def test_explain():
    srv, seen, url = serve(200, {"content": [{"type": "text", "text": "■ 何がおきたか\nかっこがたりません"}]})
    r = ai_client.explain("k", "m", "Error: Missing )", url=url)
    assert r["ok"] and "かっこ" in r["text"]
    assert "Missing )" in json.dumps(seen["body"], ensure_ascii=False) and "やさしい" in seen["body"]["system"]
    assert not ai_client.explain("k", "m", "  ")["ok"]
    srv, _, url = serve(200, {"content": []})
    assert "空" in ai_client.explain("k", "m", "x", url=url)["error"]
