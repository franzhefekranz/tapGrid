# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
# Geplante Aufgabe "tapGrid Server": startet beim Systemstart als SYSTEM, ohne Zeitlimit,
# bei Absturz nach einer Minute neu.  Aufruf durch den Installer:  aufgabe.ps1 -Exe "...\tapgrid-server.exe"
param([Parameter(Mandatory = $true)][string]$Exe)
$aktion = New-ScheduledTaskAction -Execute $Exe -WorkingDirectory (Split-Path $Exe)
$ausloeser = New-ScheduledTaskTrigger -AtStartup
$einst = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew
$wer = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName "tapGrid Server" -Action $aktion -Trigger $ausloeser -Settings $einst `
    -Principal $wer -Description "tapGrid Zeiterfassung: Datenbank und Weboberflaeche (HTTPS)" -Force | Out-Null
Start-ScheduledTask -TaskName "tapGrid Server"

# Tägliche Datensicherung um 02:15 nach ...\ProgramData\tapGrid\daten\sicherung (30 Tage)
$sich = New-ScheduledTaskAction -Execute $Exe -Argument "--sicherung" -WorkingDirectory (Split-Path $Exe)
$nachts = New-ScheduledTaskTrigger -Daily -At "02:15"
$einst2 = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "tapGrid Sicherung" -Action $sich -Trigger $nachts -Settings $einst2 `
    -Principal $wer -Description "tapGrid: taegliche Sicherung der Datenbank" -Force | Out-Null
