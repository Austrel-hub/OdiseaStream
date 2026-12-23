#define Version "0.1.0-beta.2"
[Setup]
AppId={{F11BC5FA-3890-4243-B8CB-3593E68FD439}
AppName=OdiseaStream
AppVersion={#Version}
VersionInfoVersion=0.1.0.2
AppPublisher=Austrel-hub
AppPublisherURL=https://github.com/Austrel-hub/OdiseaStream
AppSupportURL=https://github.com/Austrel-hub/OdiseaStream/issues
AppUpdatesURL=https://github.com/Austrel-hub/OdiseaStream/releases
DefaultDirName={localappdata}\Programs\OdiseaStream
DefaultGroupName=OdiseaStream
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
DisableProgramGroupPage=yes
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=OdiseaStream-{#Version}-Windows-x64-Setup
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\OdiseaStream.exe
SetupLogging=no
[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked
[Files]
Source: "..\paquete\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\OdiseaStream"; Filename: "{app}\OdiseaStream.exe"; WorkingDir: "{app}"
Name: "{group}\Guía de inicio"; Filename: "{app}\Inicio.txt"
Name: "{userdesktop}\OdiseaStream"; Filename: "{app}\OdiseaStream.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\OdiseaStream.exe"; Description: "Abrir OdiseaStream"; Flags: nowait postinstall skipifsilent
[UninstallDelete]
Type: files; Name: "{app}\vlc.log"
Type: files; Name: "{app}\psi_si_output.txt"
Type: files; Name: "{app}\.deps\vlc-3.0.24\plugins\plugins.dat"
