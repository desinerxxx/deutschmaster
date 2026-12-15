; DEUTSCH MASTER · Inno Setup kurulum betiği.
;
; Derleme (önce PyInstaller ile dist\DeutschMaster\ üretilmiş olmalı):
;   "C:\Users\User\AppData\Local\Programs\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.18.0 installer\DeutschMaster.iss
; Çıktı: installer\Output\DeutschMaster-Setup-<sürüm>.exe
;
; Kullanıcı klasörüne kurulur (yönetici yetkisi gerekmez). Otomatik güncelleme bu kurulumu
; sessiz modda (/VERYSILENT) çalıştırır; CloseApplications uygulamayı kapatır.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

#define MyAppName "DEUTSCH MASTER"
#define MyAppExe "DeutschMaster.exe"

[Setup]
AppId={{634A6ACF-ABDF-41DC-8098-E865CFE74E5C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=DEUTSCH MASTER
DefaultDirName={localappdata}\Programs\DeutschMaster
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=DeutschMaster-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExe}
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppVersion}.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; GroupDescription: "Kısayollar:"; Flags: unchecked

[Files]
Source: "..\dist\DeutschMaster\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\{#MyAppName} kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{#MyAppName} uygulamasını başlat"; Flags: nowait postinstall skipifsilent
