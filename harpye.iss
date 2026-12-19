; Harpye installer (Inno Setup 6) - built by build.bat
[Setup]
AppId={{6B1C5E52-9A0D-4C57-8E4B-4F0A7A3D2C11}
AppName=Harpye
AppVersion=1.3.2
AppPublisher=Augusto Volpi
AppCopyright=Copyright (C) 2026 Augusto Volpi
DefaultDirName={autopf}\Harpye
DefaultGroupName=Harpye
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no
AllowNoIcons=yes
UsePreviousAppDir=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=installer
OutputBaseFilename=Harpye-Setup
SetupIconFile=harpye.ico
UninstallDisplayIcon={app}\Harpye.exe
WizardStyle=modern
WizardImageFile=wizard.bmp,wizard_2x.bmp
WizardSmallImageFile=wizard_small.bmp,wizard_small_2x.bmp
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
#if FileExists(CompilerPath + "Languages\BrazilianPortuguese.isl")
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
#endif

[CustomMessages]
english.WipeData=Also remove your Harpye data (history, bookmarks, cookies)?
#if FileExists(CompilerPath + "Languages\BrazilianPortuguese.isl")
ptbr.WipeData=Remover também seus dados do Harpye (histórico, favoritos, cookies)?
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Recursive copy includes the PyInstaller-bundled qframelesswindow Acrylic/Mica wrapper and pywin32 runtime.
Source: "dist\Harpye\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Harpye"; Filename: "{app}\Harpye.exe"
Name: "{group}\{cm:UninstallProgram,Harpye}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Harpye"; Filename: "{app}\Harpye.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Harpye.exe"; Description: "{cm:LaunchProgram,Harpye}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usPostUninstall then
    if MsgBox(CustomMessage('WipeData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{%USERPROFILE}\.harpye'), True, True, True);
end;
