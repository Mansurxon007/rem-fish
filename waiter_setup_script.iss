; =====================================================================
; Inno Setup Script for Rem Fish Ofitsiant (Waiter Application)
; Password: 211087
; =====================================================================

[Setup]
AppName=Rem Fish Ofitsiant
AppVersion=1.0.0
AppPublisher=Mansurxon Isroilov
AppPublisherURL=https://t.me/Mansurxonisroilov
DefaultDirName={autopf}\Rem Fish Ofitsiant
DefaultGroupName=Rem Fish Ofitsiant
UninstallDisplayIcon={app}\REM_Fish_Ofitsiant.exe
OutputDir=InstallerOutput
OutputBaseFilename=RemFish_Ofitsiant_Setup_v1.0
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
Password=211087
Encryption=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\REM_Fish_Ofitsiant.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "my_icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Rem Fish Ofitsiant"; Filename: "{app}\REM_Fish_Ofitsiant.exe"; IconFilename: "{app}\my_icon.ico"
Name: "{autodesktop}\Rem Fish Ofitsiant"; Filename: "{app}\REM_Fish_Ofitsiant.exe"; IconFilename: "{app}\my_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\REM_Fish_Ofitsiant.exe"; Description: "{cm:LaunchProgram,Rem Fish Ofitsiant}"; Flags: nowait postinstall skipifsilent
