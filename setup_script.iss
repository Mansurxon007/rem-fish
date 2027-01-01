; =====================================================================
; Inno Setup Script for Rem Fish POS (Asosiy POS Kassa)
; Password: 211087
; =====================================================================

[Setup]
AppName=Rem Fish POS
AppVersion=1.0.0
AppPublisher=Mansurxon Isroilov
AppPublisherURL=https://t.me/Mansurxonisroilov
DefaultDirName={autopf}\Rem Fish POS
DefaultGroupName=Rem Fish POS
UninstallDisplayIcon={app}\main.exe
OutputDir=InstallerOutput
OutputBaseFilename=RemFish_Setup_v1.0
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
Source: "dist\main.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "my_icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "rem_pro_data.pkl"; DestDir: "{userappdata}\RemFish"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "rem_pro_data.pkl"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\Rem Fish POS"; Filename: "{app}\main.exe"; IconFilename: "{app}\my_icon.ico"
Name: "{autodesktop}\Rem Fish POS"; Filename: "{app}\main.exe"; IconFilename: "{app}\my_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\main.exe"; Description: "{cm:LaunchProgram,Rem Fish POS}"; Flags: nowait postinstall skipifsilent
