; Instalador de Transcripta (Inno Setup 6)
; Lo compila build.ps1:  ISCC.exe /DAppVersion=1.0.0 installer.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Transcripta"
#define AppId "Transcripta"
#define StageDir AddBackslash(SourcePath) + "stage\Transcripta"

[Setup]
AppId={{8C4F2A61-5B7E-4D3A-9E21-7F0B6C1D2E93}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=humanx123
AppPublisherURL=https://github.com/humanx123/transcripta
AppComments=Convierte el audio de videos en texto, análisis y Skills para Claude y Codex.
DefaultDirName={localappdata}\Programs\{#AppId}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#SourcePath}\dist
OutputBaseFilename={#AppId}-Setup-{#AppVersion}
SetupIconFile={#StageDir}\app\assets\transcripta.ico
UninstallDisplayIcon={app}\app\assets\transcripta.ico
UninstallDisplayName={#AppName}
LicenseFile={#StageDir}\app\LICENSE
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktop"; Description: "Crear icono en el escritorio"; GroupDescription: "Accesos directos:"

[InstallDelete]
Type: filesandordirs; Name: "{app}\app\transcripta"
Type: filesandordirs; Name: "{app}\app\static"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\app"
Type: dirifempty; Name: "{app}"

[Files]
Source: "{#StageDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#StageDir}\app\*"; DestDir: "{app}\app"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\app\run.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\assets\transcripta.ico"; Comment: "Video y audio a texto"; AppUserModelID: "Transcripta.App"
Name: "{group}\{#AppName} (en el navegador)"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\app\run.py"" --navegador"; WorkingDir: "{app}\app"; IconFilename: "{app}\app\assets\transcripta.ico"
Name: "{group}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\app\run.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\assets\transcripta.ico"; Tasks: desktop; AppUserModelID: "Transcripta.App"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Write-Host 'Descargando Microsoft Edge WebView2...'; curl.exe -L --progress-bar -o '{tmp}\MicrosoftEdgeWebview2Setup.exe' 'https://go.microsoft.com/fwlink/p/?LinkId=2124703'; Start-Process -FilePath '{tmp}\MicrosoftEdgeWebview2Setup.exe' -ArgumentList '/silent','/install' -Wait"""; StatusMsg: "Instalando WebView2 (necesario para la ventana)..."; Flags: waituntilterminated; Check: NeedWebView2
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\app\run.py"""; WorkingDir: "{app}\app"; Description: "Abrir {#AppName}"; Flags: postinstall nowait skipifsilent

[Code]
function NeedWebView2: Boolean;
var
  Version: String;
begin
  Result := True;
  if RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0') then
    Result := False;
  if RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0') then
    Result := False;
end;
