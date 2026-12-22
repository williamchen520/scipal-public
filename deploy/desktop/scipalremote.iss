; SciPal Remote portable installer.
; Build with Inno Setup (iscc.exe) after signing the source exe.

#define MyAppName "SciPal Remote"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "SciPal"
#define MyAppExeName "SciPalRemote.exe"

[Setup]
AppId={{6E8A0F44-3A31-4A80-8F8A-6E2E1B6E7C11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\SciPal\SciPalRemote
DefaultGroupName=SciPal
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist-desktop
OutputBaseFilename=SciPalRemoteSetup
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\..\dist-desktop\SciPalRemote\*"; DestDir: "{localappdata}\SciPal\SciPalRemote"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SciPal"; Filename: "{localappdata}\SciPal\SciPalRemote\{#MyAppExeName}"
Name: "{autodesktop}\SciPal"; Filename: "{localappdata}\SciPal\SciPalRemote\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"
