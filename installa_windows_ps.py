# scripts PowerShell dell'installatore Windows (GitHub di casa).
# Autore: Danilo D'Auria · licenza MIT.

PS1 = r"""
$ErrorActionPreference = 'Continue'
$Pythonw = '__PYTHONW__'
$Prog = '__PROG__'
$Utente = '__UTENTE__'
$io = "$env:USERDOMAIN\$env:USERNAME"
$principale = New-ScheduledTaskPrincipal -UserId $io -LogonType Interactive -RunLevel Limited
$regole = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)
$azione = New-ScheduledTaskAction -Execute $Pythonw -Argument ('"{0}"' -f (Join-Path $Prog 'server_pagine.py')) -WorkingDirectory $Prog
Register-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Pagine locali' -Action $azione -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $io) -Principal $principale -Settings $regole -Force | Out-Null
Start-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Pagine locali'

$azione = New-ScheduledTaskAction -Execute $Pythonw -Argument ('"{0}" --controlla --notifica' -f (Join-Path $Prog 'sincronizza.py')) -WorkingDirectory $Prog
$ripeti = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Days 3650)
$regole = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskPath '\GitHubDiCasa\' -TaskName 'Controllo novita' -Action $azione -Trigger $ripeti -Principal $principale -Settings $regole -Force | Out-Null

$sh = New-Object -ComObject WScript.Shell
$cartelle = @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'GitHub di casa'))
foreach ($c in $cartelle) {
    New-Item -ItemType Directory -Force -Path $c | Out-Null
    $l = $sh.CreateShortcut((Join-Path $c 'Sincronizza con GitHub.lnk'))
    $l.TargetPath = $Pythonw
    $l.Arguments = ('"{0}" --gui' -f (Join-Path $Prog 'sincronizza.py'))
    $l.WorkingDirectory = $Prog
    $l.IconLocation = "$env:SystemRoot\System32\shell32.dll,238"
    $l.Description = 'Scarica nel GitHub di casa le novita di GitHub'
    $l.Save()
    [IO.File]::WriteAllText((Join-Path $c 'GitHub di casa.url'), "[InternetShortcut]`r`nURL=http://localhost:3000/$Utente`r`n", [Text.Encoding]::ASCII)
    [IO.File]::WriteAllText((Join-Path $c 'Sito e progetti offline.url'), "[InternetShortcut]`r`nURL=http://localhost:8080/`r`n", [Text.Encoding]::ASCII)
}
if (-not (Get-NetFirewallRule -DisplayName 'GitHub di casa' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName 'GitHub di casa' -Direction Inbound -Protocol TCP -LocalPort 3000, 8080 -Action Allow -Profile Private | Out-Null
}
"""
