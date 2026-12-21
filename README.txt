AHK Launcher(ウェブ版)  バージョン 0.5.0

【ためしに動かす(exeを作る前に)】
  1. Python を入れる(インストールのとき「Add Python to PATH」にチェック)
  2. run_test.bat をダブルクリック
     → 画面が出れば成功です。エラーが出たら、その文字を教えてください。

【exe を作る】
  1. build_exe.bat をダブルクリック
  2. できた dist フォルダの「AHK Launcher.exe」をタスクバーにピン留め

【設定(左下の歯車)】
  Modrinth のように、左にメニュー、右に中身が出ます。
  ・表示設定 … カラーテーマ(ダーク / ライト / OLED / システムと同期)、アクセントカラー、フォント
  ・動作 … パフォーマンスモード(アニメーションを止めて軽くする)
  ・置き場所 … マクロ(.ahk)を入れるフォルダ
  ・AutoHotkey … v1 / v2 の exe の場所
  ・AI・翻訳 … AIで作る用の「APIキー」を入れる場所(翻訳は準備中)
  ・このアプリについて … バージョンなど
  ※ 設定は、変えた瞬間に反映されて、そのまま保存されます(保存ボタンはありません)。

【AIで作る】
  1. 設定 → AI・翻訳 に、APIキーを入れる(console.anthropic.com で作れます)
     ※ つかった分だけお金がかかります。お家の人に相談してね。キーは人に見せないこと。
  2. マクロの「</>」ボタン → 「AIで作る」タブに、作りたいものを日本語で書く
  3. できたコードを見て、よければ「エディタに入れる」→ 保存ボタンで保存
     (AIが作ったものは、自動では保存も実行もされません)

【自動アップデート】
  アプリを使う人は、右上に「アップデート」が出たら押すだけです。
  (新しい版の場所は、最初から rannrina7-eng/AHK-Launcher になっています)

  ■ 最初の1回だけ(GitHub に、ファイルをのせる)
    1. https://github.com/rannrina7-eng/AHK-Launcher を開く(なければ「New repository」で、名前を AHK-Launcher にして作る。Public)
    2. 「Add file → Upload files」で、この zip の中身(.github フォルダも!)を、そのままドラッグしてアップロード → Commit
       ※ 「.github」は、かくしフォルダ扱いのことがあります。見えないときは、エクスプローラーの「表示 → 隠しファイル」をオンに
    3. Settings → Actions → General → 「Workflow permissions」を「Read and write permissions」にして Save

  ■ 新しい版を出すとき(毎回)
    1. ahk_launcher.py の APP_VERSION を 0.6.0 のように大きくして、GitHub に上書きアップロード
    2. GitHub の右側「Releases → Create a new release」で、タグに v0.6.0 と入れて「Publish release」
       (タグは APP_VERSION と同じ番号にする。ちがうと、わざと失敗します)
       ※ Release を作ると GitHub が自動で exe を作って、その Release に足してくれます
    3. 数分待つと、GitHub が自動で exe を作り、Releases に AHK-Launcher.exe と .sha256 がのります
    4. みんなのアプリの右上に「アップデート」が出ます

【フォルダの中身】
  ahk_launcher.py ... 裏方(マクロを動かす・ファイルを読み書きする)
  ai_client.py ..... AIにお願いする係
  updater.py ....... アップデートの係
  tests フォルダ ... 動作チェック(pytest)
  web フォルダ ..... 見た目(index.html / style.css / app.js)
  old_tk_version ... 前のバージョン(もしものときの予備)

※ マクロの登録データ・設定は、前のバージョンと同じ場所に入っているので、そのまま引きつぎます。
※ 画面を出すために「Microsoft Edge WebView2 ランタイム」が必要です。
  Windows 10/11 には、ふつう最初から入っています。
