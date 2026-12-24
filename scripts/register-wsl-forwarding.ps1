#Requires -RunAsAdministrator
# Registers a logon task that lets WSL reach the pulse-home VM.
# The WSL network adapter is recreated after a restart with forwarding disabled.
# The commands live inside the task, so no user-editable file ever runs elevated.
$ErrorActionPreference = 'Stop'

$command = @'
$ErrorActionPreference = 'Stop'
wsl.exe -d Ubuntu-24.04 --exec /bin/true
foreach ($i in 1..30) {
    $wsl = Get-NetIPInterface -AddressFamily IPv4 -InterfaceAlias 'vEthernet (WSL*' -ErrorAction SilentlyContinue
    if ($wsl) { break }
    Start-Sleep -Seconds 2
}
if (-not $wsl) { exit 1 }
$wsl | Set-NetIPInterface -Forwarding Enabled
Set-NetIPInterface -InterfaceAlias 'vEthernet (pulse-nat)' -Forwarding Enabled
'@
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))

$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName 'pulse-wsl-forwarding' -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null
Write-Output "Registered task 'pulse-wsl-forwarding' for $user"
