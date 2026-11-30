; Instalador de ASVI (Inno Setup 6). Lo compila GitHub Actions: ver .github/workflows/build.yml
; Desarrollado por Brother Pablo Moreno (@BrotherMoreno). Licencia CC BY-NC-ND 4.0.

#ifndef AppVersion
  #define AppVersion "3.0.0"
#endif

[Setup]
AppId={{6B1D2F4A-8C37-4E5B-9A10-A5D1ABF0C0DE}
AppName=ASVI
AppVersion={#AppVersion}
AppVerName=ASVI {#AppVersion}
AppPublisher=Brother Pablo Moreno
AppPublisherURL=https://github.com/BrotherMoreno
AppSupportURL=https://github.com/BrotherMoreno/Video-to-ascci/issues
AppUpdatesURL=https://github.com/BrotherMoreno/Video-to-ascci/releases
DefaultDirName={autopf}\ASVI
DefaultGroupName=ASVI
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\installer-out
OutputBaseFilename=ASVI-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\ASVI.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\ASVI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ASVI"; Filename: "{app}\ASVI.exe"
Name: "{autodesktop}\ASVI"; Filename: "{app}\ASVI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ASVI.exe"; Description: "{cm:LaunchProgram,ASVI}"; Flags: nowait postinstall skipifsilent
