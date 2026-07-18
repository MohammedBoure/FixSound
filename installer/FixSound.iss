#define AppName "FixSound"
#define AppVersion "0.2.0"
#define AppPublisher "MohammedBoure"
#define AppExeName "FixSound.exe"
#define SourceDir "..\dist\FixSound"

[Setup]
AppId={{A5A8D1E9-0A3A-4D91-9A4C-5A3C41E0D7A1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\FixSound
DefaultGroupName=FixSound
OutputDir=..\release
OutputBaseFilename=FixSound-Setup-{#AppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#AppExeName}

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\FixSound"; Filename: "{app}\{#AppExeName}"
Name: "{commondesktop}\FixSound"; Filename: "{app}\{#AppExeName}"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch FixSound"; Flags: nowait postinstall skipifsilent

