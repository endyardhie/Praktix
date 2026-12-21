#ifndef AppVersion
#define AppVersion "0.5.2"
#endif
#ifndef AppFileVersion
#define AppFileVersion "0.5.2.0"
#endif
#define AppId "{{A76BBA8F-5815-4D22-B548-9F562B0C8D71}"

[Setup]
AppId={{A76BBA8F-5815-4D22-B548-9F562B0C8D71}
AppName=Praktix
AppVersion={#AppVersion}
VersionInfoCompany=Endy Ardhie
VersionInfoProductName=Praktix
VersionInfoProductVersion={#AppFileVersion}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoVersion={#AppFileVersion}
VersionInfoTextVersion={#AppFileVersion}
VersionInfoDescription=Praktix Setup
VersionInfoCopyright=Copyright (c) 2026 Endy Ardhie
AppPublisher=Endy Ardhie
AppPublisherURL=https://github.com/endyardhie/Praktix
AppSupportURL=https://github.com/endyardhie/Praktix/issues
DefaultDirName={localappdata}\Programs\Praktix
DefaultGroupName=Praktix
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Praktix-{#AppVersion}-Windows-x64-Setup
SetupIconFile=..\assets\branding\app.ico
UninstallDisplayIcon={app}\Praktix.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes
SetupLogging=yes

[Files]
Source: "..\dist\Praktix\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Praktix"; Filename: "{app}\Praktix.exe"
Name: "{group}\Pengaturan Praktix"; Filename: "{app}\Praktix.exe"; Parameters: "--settings"
Name: "{group}\Hapus Praktix"; Filename: "{uninstallexe}"

[Registry]
Root: HKCU; Subkey: "Software\Classes\CLSID\{#AppId}"; ValueType: string; ValueData: "Praktix"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\CLSID\{#AppId}\InprocServer32"; ValueType: string; ValueData: "{app}\PraktixShell.dll"
Root: HKCU; Subkey: "Software\Classes\CLSID\{#AppId}\InprocServer32"; ValueType: string; ValueName: "ThreadingModel"; ValueData: "Apartment"
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.png\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.webp\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.avif\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey

Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey

; Elevated processes (UAC off, Arke or Explorer run as administrator) ignore per-user COM
; registrations, so an installer that already has admin rights also registers machine-wide.
Root: HKLM; Subkey: "Software\Classes\CLSID\{#AppId}"; ValueType: string; ValueData: "Praktix"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\CLSID\{#AppId}\InprocServer32"; ValueType: string; ValueData: "{app}\PraktixShell.dll"; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\CLSID\{#AppId}\InprocServer32"; ValueType: string; ValueName: "ThreadingModel"; ValueData: "Apartment"; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.png\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.webp\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.avif\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin
Root: HKLM; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shellex\ContextMenuHandlers\Praktix"; ValueType: string; ValueData: "{#AppId}"; Flags: uninsdeletekey; Check: IsAdmin

[Run]
Filename: "{app}\Praktix.exe"; Flags: nowait; Check: IsUpdate


[Code]
function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:update|0}') = '1';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ConfigDir, ConfigPath: String;
begin
  if CurStep = ssPostInstall then begin
    ConfigDir := ExpandConstant('{localappdata}\Praktix\config');
    ConfigPath := ConfigDir + '\config.json';
    ForceDirectories(ConfigDir);
    if not FileExists(ConfigPath) then
      SaveStringToFile(ConfigPath, '{"speed":0,"threads":4}' + #13#10, False);
  end;
end;

[Messages]
FinishedLabel=Praktix sudah terpasang.%n%nPilih gambar atau PDF di File Explorer, lalu klik kanan > Praktix. Pada Windows 11, pilih Show more options terlebih dahulu.%n%nBuka Praktix dari menu Start untuk pengaturan watermark, bingkai, kualitas, dan uninstall. Pemrosesan file dilakukan melalui klik kanan.
