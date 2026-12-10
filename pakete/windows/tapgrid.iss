; SPDX-License-Identifier: GPL-3.0-or-later
; Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
; Inno Setup 6: Windows-Installer aus dist\tapGrid (PyInstaller).
;   iscc /DVersion=1.1.1 pakete\windows\tapgrid.iss   ->  dist\pakete\tapGrid-Setup-1.1.1.exe

#ifndef Version
  #define Version "0.0.0"
#endif
#define Quelle "..\..\dist\tapGrid"
#define Daten "{commonappdata}\tapGrid"

[Setup]
AppId={{6C2D4E0A-7F1B-4B8E-9C35-1A7E2B9D4F60}
AppName=tapGrid
AppVersion={#Version}
AppVerName=tapGrid {#Version}
AppPublisher=Taxis Instruments
AppPublisherURL=https://github.com/franzhefekranz/tapGrid
AppSupportURL=https://github.com/franzhefekranz/tapGrid/wiki
DefaultDirName={autopf}\tapGrid
DefaultGroupName=tapGrid
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist\pakete
OutputBaseFilename=tapGrid-Setup-{#Version}
SetupIconFile=tapgrid.ico
UninstallDisplayIcon={app}\tapgrid-server.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.AufgabeServer=Server auf diesem PC (Datenbank und Weboberfläche, startet mit Windows)
en.AufgabeServer=Server on this PC (database and web interface, starts with Windows)
de.AufgabeCA=Diesem PC das tapGrid-Stammzertifikat vertrauen (keine Browser-Warnung)
en.AufgabeCA=Trust the tapGrid root certificate on this PC (no browser warning)
de.AufgabeFirewall=Windows-Firewall für Port 80 und 443 öffnen (Handys, andere PCs, Terminals)
en.AufgabeFirewall=Open Windows Firewall for ports 80 and 443 (phones, other PCs, terminals)
de.AufgabeEinzelplatz=Einzelplatz für Selbstständige (eine Person, mit dem Handy stempeln, Aufträge)
en.AufgabeEinzelplatz=Single user for the self-employed (one person, clocking by phone, orders)
de.AufgabeTerminal=Terminal bei der Anmeldung starten
en.AufgabeTerminal=Start terminal at logon
de.Gruppe=Weitere Aufgaben:
en.Gruppe=Additional tasks:
de.Weboberflaeche=tapGrid Weboberfläche
en.Weboberflaeche=tapGrid web interface
de.Konfiguration=Konfiguration bearbeiten
en.Konfiguration=Edit configuration
de.Datenordner=Datenordner
en.Datenordner=Data folder
de.Zertifikat=Stammzertifikat (für Handys und andere PCs)
en.Zertifikat=Root certificate (for phones and other PCs)
de.Sichern=Jetzt sichern
en.Sichern=Back up now
de.Passwort=Erstes Administrator-Passwort anzeigen
en.Passwort=Show first administrator password
de.Oeffnen=Weboberfläche öffnen
en.Oeffnen=Open web interface
de.Einrichten=tapGrid wird eingerichtet …
en.Einrichten=Setting up tapGrid …

[Tasks]
Name: "server"; Description: "{cm:AufgabeServer}"; GroupDescription: "{cm:Gruppe}"
Name: "server\ca"; Description: "{cm:AufgabeCA}"
Name: "server\firewall"; Description: "{cm:AufgabeFirewall}"
Name: "server\einzelplatz"; Description: "{cm:AufgabeEinzelplatz}"; Flags: unchecked
Name: "terminal"; Description: "{cm:AufgabeTerminal}"; GroupDescription: "{cm:Gruppe}"; Flags: unchecked

[Dirs]
Name: "{#Daten}"; Permissions: users-modify

[Files]
Source: "{#Quelle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "aufgabe.ps1"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{cm:Weboberflaeche}"; Filename: "https://localhost/"; IconFilename: "{app}\tapgrid-server.exe"
Name: "{group}\tapGrid Terminal"; Filename: "{app}\tapgrid-terminal.exe"
Name: "{group}\{cm:Konfiguration}"; Filename: "notepad.exe"; Parameters: """{#Daten}\config.ini"""
Name: "{group}\{cm:Datenordner}"; Filename: "{#Daten}"
Name: "{group}\{cm:Sichern}"; Filename: "{app}\tapgrid-server.exe"; Parameters: "--sicherung"; Tasks: server
Name: "{group}\{cm:Zertifikat}"; Filename: "{#Daten}\tls\ca.crt"; Tasks: server
Name: "{autodesktop}\tapGrid"; Filename: "https://localhost/"; IconFilename: "{app}\tapgrid-server.exe"; Tasks: server
Name: "{userstartup}\tapGrid Terminal"; Filename: "{app}\tapgrid-terminal.exe"; Tasks: terminal

[Run]
; kommentierte config.ini anlegen (auch für reine Terminal-PCs); vorhandene bleibt
Filename: "{app}\tapgrid-server.exe"; Parameters: "--konfiguration"; Flags: runhidden waituntilterminated
; Datenbank, erster Administrator, Zertifikate (beim Update bleibt alles erhalten)
Filename: "{app}\tapgrid-server.exe"; Parameters: "--einrichten"; StatusMsg: "{cm:Einrichten}"; Flags: runhidden waituntilterminated; Tasks: server
Filename: "{app}\tapgrid-server.exe"; Parameters: "--einrichten --einzelplatz"; Flags: runhidden waituntilterminated; Tasks: server\einzelplatz
Filename: "{sys}\certutil.exe"; Parameters: "-f -addstore Root ""{#Daten}\tls\ca.crt"""; Flags: runhidden waituntilterminated; Tasks: server\ca
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""tapGrid"""; Flags: runhidden waituntilterminated; Tasks: server\firewall
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""tapGrid"" dir=in action=allow protocol=TCP localport=80,443"; Flags: runhidden waituntilterminated; Tasks: server\firewall
; Dienst: geplante Aufgabe beim Systemstart als SYSTEM (ohne Anmeldung, ohne Fenster)
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\aufgabe.ps1"" -Exe ""{app}\tapgrid-server.exe"""; Flags: runhidden waituntilterminated; Tasks: server
Filename: "notepad.exe"; Parameters: """{#Daten}\ERSTES_PASSWORT.txt"""; Description: "{cm:Passwort}"; Flags: postinstall skipifsilent nowait; Tasks: server; Check: PasswortDa
Filename: "https://localhost/"; Description: "{cm:Oeffnen}"; Flags: postinstall shellexec skipifsilent nowait; Tasks: server

[UninstallRun]
Filename: "{sys}\schtasks.exe"; Parameters: "/End /TN ""tapGrid Server"""; Flags: runhidden; RunOnceId: "Ende"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /F /TN ""tapGrid Server"""; Flags: runhidden; RunOnceId: "Aufgabe"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /F /TN ""tapGrid Sicherung"""; Flags: runhidden; RunOnceId: "Sicherung"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""tapGrid"""; Flags: runhidden; RunOnceId: "Firewall"
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM tapgrid-server.exe"; Flags: runhidden; RunOnceId: "Prozess"

[Code]
function PasswortDa: Boolean;
begin
  Result := FileExists(ExpandConstant('{#Daten}\ERSTES_PASSWORT.txt'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  { vor dem Kopieren: laufenden Server beenden, damit die Dateien ersetzt werden können }
  if CurStep = ssInstall then
  begin
    Exec(ExpandConstant('{sys}\schtasks.exe'), '/End /TN "tapGrid Server"', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM tapgrid-server.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  end;
end;
