[Setup]
AppName=MBOX File Converter
AppVersion=1.0.0
AppPublisher=Pranava Mohan
AppPublisherURL=https://github.com/pranav377/MBOX-converter
AppSupportURL=https://github.com/pranav377/MBOX-converter
AppUpdatesURL=https://github.com/pranav377/MBOX-converter
DefaultDirName={autopf}\MBOX File Converter
DefaultGroupName=MBOX File Converter
AllowNoIcons=yes
OutputDir=dist_installer
OutputBaseFilename=MBOX_File_Converter_Setup
SetupIconFile=mbox-file-Converter.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern

LicenseFile=LICENSE.txt

[Files]
Source: "dist\main\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\MBOX File Converter"; Filename: "{app}\main.exe"; IconFilename: "{app}\main.exe"; IconIndex: 0
Name: "{autodesktop}\MBOX File Converter"; Filename: "{app}\main.exe"; Tasks: desktopicon; IconFilename: "{app}\main.exe"; IconIndex: 0;

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Run]
Filename: "{app}\main.exe"; Description: "{cm:LaunchProgram,MBOX File Converter}"; Flags: nowait postinstall skipifsilent

[Messages]
SetupAppTitle=MBOX File Converter Setup
WizardWelcomeTitle=Welcome to the [name/SetupAppName] Setup Wizard
WizardWelcomeLabel=This wizard will guide you through the installation of [name/SetupAppName].
WizardSelectDir=Select Destination Location
WizardSelectComponents=Select Components
WizardSelectProgramGroup=Select Start Menu Folder
WizardSelectAdditionalTasks=Select Additional Tasks
WizardReady=Ready to Install
WizardInstalling=Installing
WizardFinished=Completing the [name/SetupAppName] Setup Wizard
ClickFinish=Click Finish to exit this wizard.

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"