; Instalador de Multall Studio (Inno Setup 6). Lo compila construir.bat si encuentra ISCC.exe.
; Instalación por usuario (sin permisos de administrador) en %LOCALAPPDATA%\Programs.
#define MyAppName "Multall Studio"
#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\_build\dist\Multall Studio"
#endif

[Setup]
AppId={{6F1C2B7E-4D3A-4E8B-9C21-5A7D3E9B1F42}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Andrés Moya Rodríguez (TFG)
DefaultDirName={localappdata}\Programs\Multall Studio
DefaultGroupName=Multall Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=MultallStudio-{#MyAppVersion}-instalador
SetupIconFile=multall_studio.ico
UninstallDisplayIcon={app}\Multall Studio.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Multall Studio"; Filename: "{app}\Multall Studio.exe"
Name: "{autoprograms}\Multall Studio - manual (español)"; Filename: "{app}\docs\Manual_Multall_Studio.pdf"
Name: "{autoprograms}\Multall Studio - manual (English)"; Filename: "{app}\docs\Manual_Multall_Studio_EN.pdf"
Name: "{autodesktop}\Multall Studio"; Filename: "{app}\Multall Studio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Multall Studio.exe"; Description: "{cm:LaunchProgram,Multall Studio}"; Flags: nowait postinstall skipifsilent
