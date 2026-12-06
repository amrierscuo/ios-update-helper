# Elevated watcher started by iOS Update Helper before an update.
# Listens for Apple USB arrivals (iuh-driverctl watch, event-driven) and binds WinUSB to each Recovery Mode
# composite instance (USB\VID_05AC&PID_1281, no MI_xx) that does not already use WinUSB. Each binding is
# journaled first (see Undo-IuhBinding). Requires the native helper; there is no fallback.
# Stops when -StopFile appears or after -Minutes.
# SPDX-License-Identifier: GPL-3.0-or-later
param(
    [Parameter(Mandatory)][string]$InfPath,
    [int]$Minutes = 90,
    [Parameter(Mandatory)][string]$StopFile,
    [Parameter(Mandatory)][string]$LogFile,
    [Parameter(Mandatory)][string]$Journal
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'IosUpdateHelper.Drivers.psd1') -Force

function Write-Log([string]$Text) {
    # Instance IDs end with device-specific data: only the prefix is logged.
    $safe = $Text -replace '(USB\\VID_05AC&PID_[0-9A-Fa-f]{4})(&MI_[0-9A-Fa-f]{2})?\\\S+', '$1$2\<redacted>'
    "$(Get-Date -Format 'HH:mm:ss') $safe" | Out-File -LiteralPath $LogFile -Append -Encoding utf8
}

function Repair-Instance([string]$InstanceId) {
    if (-not (Test-IuhRecoveryParent $InstanceId)) { return }
    try {
        $rc = Set-IuhWinUsbOnInstance -InstanceId $InstanceId -InfPath $InfPath -Journal $Journal -Confirm:$false
        Write-Log "WinUSB on $InstanceId rc=$rc"
    } catch { Write-Log "bind failed on ${InstanceId}: $($_.Exception.Message)" }
}

if (-not (Test-IuhAdmin)) { Write-Log 'not elevated, exiting'; exit 5 }
$ctl = Get-IuhDriverCtl
if (-not $ctl) { Write-Log 'native helper missing: no driver will be changed'; exit 6 }
if (-not (Test-Path -LiteralPath $InfPath)) { Write-Log 'INF not found'; exit 7 }
Write-Log "watcher started for $Minutes minutes (pid $PID)"
$deadline = (Get-Date).AddMinutes($Minutes)

Get-IuhAppleUsbDevice | ForEach-Object { Repair-Instance $_.InstanceId }

$psi = [Diagnostics.ProcessStartInfo]::new($ctl, 'watch')
$psi.RedirectStandardOutput = $true; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
$proc = [Diagnostics.Process]::Start($psi)
try {
    $task = $null
    while ((Get-Date) -lt $deadline -and -not (Test-Path -LiteralPath $StopFile)) {
        if ($null -eq $task) { $task = $proc.StandardOutput.ReadLineAsync() }
        if (-not $task.Wait(500)) { continue }
        $line = $task.Result; $task = $null
        if ($null -eq $line) { Write-Log 'native watcher ended'; break }
        $evt = $line | ConvertFrom-Json
        if ($evt.event -eq 'arrival') {
            Start-Sleep -Milliseconds 700   # let Windows finish its own driver selection first
            Repair-Instance $evt.InstanceId
        }
    }
} finally {
    if (-not $proc.HasExited) { $proc.Kill() }
    Write-Log 'watcher stopped'
}
