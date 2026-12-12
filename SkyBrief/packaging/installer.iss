; Inno Setup script for SkyBrief-Setup-<version>.exe
; Build: iscc /DAppVersion=0.6.0 packaging\installer.iss   (after PyInstaller has made dist\SkyBrief)
#ifndef AppVersion
  #define AppVersion "0.6.0"
#endif

[Setup]
AppId={{6B1E5F2A-3C47-4E8B-9D21-3A5B9C0E7F41}
AppName=SkyBrief
AppVersion={#AppVersion}
AppPublisher=SkyBrief
AppPublisherURL=https://skybrief.bennyeheyman.workers.dev
AppSupportURL=https://skybrief.bennyeheyman.workers.dev/setup.html#faq
DefaultDirName={localappdata}\Programs\SkyBrief
DefaultGroupName=SkyBrief
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=SkyBrief-Setup-{#AppVersion}
SetupIconFile=skybrief.ico
UninstallDisplayIcon={app}\SkyBrief.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; SkyBrief artwork (made by packaging/make_installer_art.py); Inno picks the size for the screen's scaling
WizardImageFile=installer-art\wizard-100.bmp,installer-art\wizard-150.bmp,installer-art\wizard-200.bmp
WizardSmallImageFile=installer-art\header-100.bmp,installer-art\header-150.bmp,installer-art\header-200.bmp
CloseApplications=yes
RestartApplications=no
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "msfs"; Description: "Add SkyBrief to MSFS 2024 (EFB tablet app, start with the sim)"; GroupDescription: "Flight Simulator:"

[Files]
Source: "..\dist\SkyBrief\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SkyBrief"; Filename: "{app}\SkyBrief.exe"
Name: "{group}\SkyBrief demo (sample flight)"; Filename: "{app}\SkyBrief.exe"; Parameters: "--demo --port 5181"
Name: "{autodesktop}\SkyBrief"; Filename: "{app}\SkyBrief.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SkyBrief.exe"; Parameters: "--msfs install"; StatusMsg: "Adding SkyBrief to MSFS 2024..."; Flags: runhidden waituntilterminated; Tasks: msfs
Filename: "{app}\SkyBrief.exe"; Parameters: "--msfs autostart on"; Flags: runhidden waituntilterminated; Tasks: msfs
Filename: "{app}\SkyBrief.exe"; Description: "Start SkyBrief"; Flags: nowait postinstall

[Messages]
WelcomeLabel1=Welcome aboard SkyBrief
WelcomeLabel2=SkyBrief is your free copilot for Microsoft Flight Simulator 2024: plain-English briefings from SimBrief, live VATSIM ATC and clearances, spoken callouts, voice commands, checklists and a logbook that grades your landings.%n%nThis will install [name/ver] on your computer. Close MSFS before continuing.
FinishedHeadingLabel=You're cleared for departure
FinishedLabel=SkyBrief is installed. A short setup runs the first time you open it, then a quick tour shows you around.%n%nHave a good flight.
ClickFinish=Click Finish to close Setup.

[UninstallRun]
Filename: "{app}\SkyBrief.exe"; Parameters: "--msfs autostart off"; Flags: runhidden waituntilterminated; RunOnceId: "SkyBriefAutostartOff"
