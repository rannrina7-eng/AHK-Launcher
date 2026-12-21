# AIで作る + 自動アップデート Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** 「AIで作る」タブを実際に動かし、右上の「アップデート」ピルからアプリ内で自動更新できるようにする。

**Architecture:** 新しい Python モジュール `ai_client.py`（キー保護・API呼び出し・コード抜き出し）と `updater.py`（GitHub確認・ダウンロード・SHA256検証・入れ替えバッチ）を作り、`ahk_launcher.py` の `Api` から呼ぶ。画面（web/）はピルとAIペインと設定ペインを足す。ネット部分はローカルのにせサーバーでテストする。

**Tech Stack:** Python stdlib (urllib, hashlib, ctypes, threading), pywebview, puppeteer-core + mock.js.

**Spec:** docs/superpowers/specs/2026-12-21-ai-and-autoupdate-design.md

## Global Constraints
- AI生成コードは自動保存・自動実行しない（エディタに入れるだけ。保存は既存の保存ボタン）。
- APIキーは exe に埋め込まない。画面(JS)にキーを返さない（`get_state` に含めない）。
- 更新ファイルは HTTPS かつ github.com 系ホストのみ。SHA256 が取れない/合わない場合は入れ替えない。
- 既定モデル `claude-sonnet-5-5`、設定で変更可。APIは `https://api.anthropic.com/v1/messages`, header `anthropic-version: 2023-06-01`。
- 更新元リポジトリ設定 `update_repo`（形式 `^[\w.-]+/[\w.-]+$`）。空なら更新機能は休止（ピル非表示）。
- 説明文は小学生にもわかる日本語。バージョンを 0.5.0 にする。

## Review Focus
- キー未設定でAI生成 → 設定へ案内する日本語エラー。
- 401/429/ネット断/空応答 → それぞれ日本語エラー、アプリは落ちない。
- AIが ``` で囲んで返す/前置きを付ける → コードだけ取り出す。
- `update_repo` が不正（`../x`、空白、URL） → 拒否。
- ダウンロードが壊れている（SHA不一致） → ファイル削除、入れ替えない。
- ソース(.py)実行中の「アップデート」 → 入れ替えず配布ページを開く案内。

---

### Task 1: ai_client.py

**Files:** Create `ai_client.py`; Test `tests/test_ai_client.py`

**Interfaces — Produces:**
- `protect(text: str) -> str`, `unprotect(blob: str) -> str`（Windows: DPAPI `dpapi:`+base64、他: `plain:`+base64。壊れた入力は `""`）
- `extract_code(text: str) -> str`
- `generate(api_key, model, prompt, version, current_code="", url=API_URL, timeout=60) -> {"ok": bool, "code": str, "error": str}`

- [ ] Step 1: テスト `test_protect_roundtrip`（`unprotect(protect("sk-abc"))=="sk-abc"`、`protect` の結果に "sk-abc" を含まない）、`test_extract_code`（```ahk\nMsgBox\n``` → `MsgBox`、前置き+フェンス → 中身だけ、フェンスなし → trim したそのまま）、`test_generate_*`（ローカル http.server で 200/401/429/空content/接続拒否 を返し、`ok`/`error` に「キー」「回数」「つながりません」「空」を含む日本語が入ること。送信bodyに `model`, version(v1/v2)の指示, 依頼文が入ること）。
- [ ] Step 2: 実行して失敗を確認 `python -m pytest tests/test_ai_client.py -q`
- [ ] Step 3: 実装。system指示=「AutoHotkey v{1|2} の .ahk コードだけを返す。説明文なし。v2は #Requires AutoHotkey v2.0」、current_code があれば user メッセージに添える。`max_tokens=4000`。
- [ ] Step 4: 全テスト合格を確認

### Task 2: updater.py

**Files:** Create `updater.py`; Test `tests/test_updater.py`

**Interfaces — Produces:**
- `valid_repo(s) -> bool`; `is_newer(latest: str, current: str) -> bool`（先頭 `v` 無視、`0.10.0 > 0.9.0`、不正文字列は False）
- `ALLOWED_HOSTS` (set), `REQUIRE_HTTPS = True`; `host_ok(url) -> bool`
- `check(repo, current, api_base="https://api.github.com") -> {"ok", "available", "version", "asset_url", "page_url", "sha256" (str|""), "error"}`（asset=名前が `.exe` で終わる最初のもの。sha256 は asset の `digest` が `sha256:` 始まりならそれ、なければ `<asset名>.sha256` アセットの本文先頭トークン）
- `download(url, dest, sha256, progress=None) -> {"ok","error"}`（host_ok でなければ拒否、sha256 空/不一致ならファイル削除して失敗）
- `swap_script(new_exe, cur_exe, pid) -> str`（バッチ文字列。pid 終了待ち→`move /y`→`start ""`。リトライ付き）

- [ ] Step 1: テスト：`is_newer` の表、`valid_repo("a/b")` True / `"../x"`,`"a b/c"`,`"https://github.com/a/b"`,`""` False、ローカルサーバー（`ALLOWED_HOSTS` に 127.0.0.1、`REQUIRE_HTTPS=False` を monkeypatch）で `check`：新しい版あり/同じ版/exeアセット無し/404、digest 経由と .sha256 経由の両方；`download` 成功・SHA不一致でファイル消える・外部ホスト拒否；`swap_script` に cur_exe/new_exe/pid が入る。
- [ ] Step 2: 失敗確認
- [ ] Step 3: 実装（urllib、User-Agent 付き、timeout 15、`Accept: application/vnd.github+json`）
- [ ] Step 4: 合格確認

### Task 3: Api への組み込み

**Files:** Modify `ahk_launcher.py`（`APP_VERSION="0.5.0"`、import、Api メソッド、`save_settings`、`get_state`）; Test `tests/test_api_new.py`（fake APPDATA、既存 pytest_api.py の流儀）

**Interfaces — Produces（JSから呼ぶ）:**
- settings に `update_repo`, `ai_model`（既定 `claude-sonnet-5-5`）、`ai_key`（保護済み文字列、get_state/保存応答では返さない）
- `save_settings({"update_repo": ...})`：不正は `{"ok":False,"error":...}`
- `save_ai_settings(patch: {"api_key"?: str, "model"?: str, "clear_key"?: bool}) -> {"ok"}`; `get_ai_info() -> {"has_key": bool, "model": str, "hint": "…末尾4文字"}`
- `ai_generate(macro_id: str, prompt: str, use_current: bool) -> {"ok","code","error"}`（キー無し→「設定の『AI・翻訳』でキーを入れてね」系エラー。依頼文が空でもエラー）
- `check_update() -> state`、`install_update() -> {"ok","error"}`（ダウンロードはスレッド、`update.state` = idle|checking|downloading|ready|error|none、`progress` 0-100）、`open_release_page()`
- `get_state()["update"] = {"state","available","version","verified","progress","error","frozen"}`、`get_state()["settings"]` に `ai_key` を含めない
- frozen でないとき `install_update` は `{"ok":False,"error":"ソースから動かしているので…配布ページを開いてね","page":True}`

- [ ] Step 1: テスト：キー保存後 `get_state()` の JSON に生のキー文字列が出ない、`get_ai_info().has_key`、不正 repo 拒否、キー無しで `ai_generate` がエラー、`update_repo` 空で `update.state=="none"`、ローカルサーバー経由で `check_update` が `available True`、SHA無しなら `verified False`。
- [ ] Step 2: 失敗確認
- [ ] Step 3: 実装。起動時チェックは画面側(JS)が呼ぶ。`install_update` 成功時は `_stop_all()` → swap_script を `DATA_DIR/update.bat` に書いて `subprocess.Popen(["cmd","/c",bat], creationflags=DETACHED|NO_WINDOW)` → `os._exit(0)`（テストでは `_exit` を差し替え可能にするため `self._quit` を使う）。
- [ ] Step 4: 既存 `pytest_api.py`（/home/claude/test2）と新テスト合格確認

### Task 4: 画面（アップデートピル・AIペイン・設定）

**Files:** Modify `web/index.html`（`#upd` ボタン）、`web/style.css`、`web/app.js`（AIペイン、`renderUpdate()`、設定「AI・翻訳」「このアプリについて」に更新元と確認ボタン、バッジ「準備中」除去、起動時と1時間ごと `check_update`）、`/home/claude/test2/mock.js`（新メソッド）、`/home/claude/test2/run.mjs`

**Behavior:**
- `#upd`：`state.update.available` のとき「⬆ アップデート v0.5.0」を右上（pillの左）に表示、押すと確認ダイアログ（「新しい版 vX があります。いま入れかえますか？ アプリは一度とじて、自動で開きなおします」/ `verified` でないか frozen でないなら主ボタンは「配布ページを開く」）。ダウンロード中は「ダウンロード中 NN%」。
- AIペイン：依頼文 textarea、v1/v2 はマクロの resolved を使用、「いまのコードも見せる」チェック、「AIに作ってもらう」ボタン、生成中は回転アイコン、結果は読み取り専用プレビュー＋「エディタに入れる」（コード画面に切替え、dirty にする。保存はしない）と「もう一度」。キー無し時は設定を開くボタン付きの案内。費用の注意文を常時表示。
- 設定「AI・翻訳」：APIキー入力（password、保存後は `…abcd` 表示、「消す」）、モデル名、注意書き（お金がかかる／お家の人に相談／キーは人に見せない）。日本語翻訳は「準備中」のまま一行。

- [ ] Step 1: mock.js に `get_ai_info, save_ai_settings, ai_generate, check_update, install_update, open_release_page` と state.update を追加。run.mjs に失敗するテストを追加：update.available でピル表示→クリックで確認→「入れかえる」で `install_update` が呼ばれる／キー無しでAIペインに案内／キー保存→生成→プレビュー→「エディタに入れる」で textarea に入り dirty／キーが画面HTMLに出ない／update 無しでピル非表示／perf mode でも動く。
- [ ] Step 2: 実行して失敗確認 `cd /home/claude/test2 && node run.mjs`
- [ ] Step 3: 実装
- [ ] Step 4: 全合格 + スクリーンショット目視（ピル、AIペイン、設定）

### Task 5: 仕上げ

**Files:** Modify `README.txt`（AI の使い方、GitHub で更新を配る手順：リポジトリ作成→exe を Release に添付→`.sha256` ファイルも添付（`certutil -hashfile "AHK Launcher.exe" SHA256`）→設定に `ユーザー名/リポジトリ名`）、`build_exe.bat`（変更不要なら触らない。`ai_client`/`updater` は import で自動同梱）

- [ ] Step 1: 全テスト（pytest 全部＋run.mjs）再実行して合格を確認
- [ ] Step 2: zip を作り直し `/mnt/user-data/outputs/AHK_Launcher_Web.zip`（tests と docs は含めてよい、`__pycache__` は除く）
- [ ] Step 3: SendUserFile で送る
