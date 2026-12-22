; The Windows installer (Inno Setup 6):  iscc /DVersion=0.6.2 packaging\windows\brainplug.iss
; It installs for this user only, so it never asks for an administrator's password.
#ifndef Version
  #error Pass the version: iscc /DVersion=1.2.3
#endif

[Setup]
AppId={{B0B6C2A4-6E0F-4C55-9C0E-5B1E7D0A41F3}
AppName=Brainplug
AppVersion={#Version}
AppPublisher=Juan Rodríguez
AppPublisherURL=https://brainplug.app/
AppSupportURL=https://github.com/juanrde/brainplug/issues
DefaultDirName={localappdata}\Programs\Brainplug
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\..\dist
; always the same name, so that the download link never changes; the version is in its properties
VersionInfoVersion={#Version}
OutputBaseFilename=Brainplug-Setup
SetupIconFile=brainplug.ico
UninstallDisplayIcon={app}\Brainplug.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; an assistant may be running brainplug-cli.exe: close it so that it can be replaced
CloseApplications=force
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; files of the previous version that this one no longer has
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\Brainplug\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; Microsoft's own installer of WebView2, which draws the window. Windows 11 has it already
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2

[Icons]
Name: "{autoprograms}\Brainplug"; Filename: "{app}\Brainplug.exe"
Name: "{autodesktop}\Brainplug"; Filename: "{app}\Brainplug.exe"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "WebView2 (Microsoft)…"; Check: NeedsWebView2
Filename: "{app}\Brainplug.exe"; Description: "{cm:LaunchProgram,Brainplug}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2 = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function NeedsWebView2: Boolean;
var
  Found: String;
begin
  Result := not ((RegQueryStringValue(HKLM32, 'SOFTWARE\' + WebView2, 'pv', Found) and (Found <> '') and (Found <> '0.0.0.0'))
    or (RegQueryStringValue(HKCU, 'Software\' + WebView2, 'pv', Found) and (Found <> '') and (Found <> '0.0.0.0')));
end;
