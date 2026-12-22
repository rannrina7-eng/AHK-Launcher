; AHK Launcher のインストーラー(Inno Setup 6)
; 作り方: ISCC.exe /DAppVer=0.7.0 installer.iss  → dist\AHK-Launcher_Setup.exe
#ifndef AppVer
  #error AppVer をつけてね(例: ISCC /DAppVer=0.7.0 installer.iss)
#endif
#define AppName "AHK Launcher"

[Setup]
; AppId は変えないこと(変えると、別のアプリとして2つ入ってしまう)
AppId={{6B0F1C52-7C1E-4E0B-9A55-3D1C2F7A9E41}
AppName={#AppName}
AppVersion={#AppVer}
AppPublisher=rannrina7-eng
AppPublisherURL=https://github.com/rannrina7-eng/AHK-Launcher
VersionInfoVersion={#AppVer}
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppName}.exe
; 管理者の許可がいらない場所に入れる(右上のボタンで、自分で入れかえられるように)
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#AppName}
DisableDirPage=yes
DisableProgramGroupPage=yes
AppMutex=AHKLauncher_Running
CloseApplications=no
SetupIconFile=app.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
MinVersion=10.0
OutputDir=dist
OutputBaseFilename=AHK-Launcher_Setup

[Languages]
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

; 右下にかくれて動いていることがあるので、終わらせ方も書く
[Messages]
ja.SetupAppRunningError=%1 が動いています。%n%n画面右下のアイコンを右クリックして「終了」をえらんでから、「OK」を押してください。
ja.UninstallAppRunningError=%1 が動いています。%n%n画面右下のアイコンを右クリックして「終了」をえらんでから、「OK」を押してください。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "dist\AHK-Launcher.exe"; DestDir: "{app}"; DestName: "{#AppName}.exe"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; 「パソコンをつけたら開く」を消す(入れるときは、何も書かない)
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "AHKLauncher"; Flags: uninsdeletevalue

; マクロと設定(%APPDATA%\AHKLauncher)は、消さずに残す
[UninstallDelete]
Type: files; Name: "{app}\{#AppName}.exe.bak"
Type: files; Name: "{app}\{#AppName}.exe.new"
Type: files; Name: "{userprograms}\{#AppName}\*.lnk"
Type: dirifempty; Name: "{userprograms}\{#AppName}"
