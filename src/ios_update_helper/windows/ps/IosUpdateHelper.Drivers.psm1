# IosUpdateHelper.Drivers - Apple USB driver handling for iOS updates on Windows.
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Rules:
# * Read-only functions run unelevated.
# * Binding WinUSB is done only through the native helper (iuh-driverctl install = DiInstallDevice on ONE
#   device instance). There is no hardware-ID-wide fallback.
# * Only the Recovery Mode composite parent USB\VID_05AC&PID_1281\... is ever changed (never MI_xx
#   interfaces, never PID_12AC restore mode or normal-mode devices).
# * Every change is written to a local journal BEFORE it is made, with the driver that was bound before,
#   so it can be undone after a crash. The journal stays on this computer (it contains instance IDs).
# * Driver packages that already existed are never removed implicitly.

Set-StrictMode -Version Latest

$script:RecoveryPrefix = 'USB\VID_05AC&PID_1281\'

function Test-IuhAdmin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-IuhDriverCtl {
    <# Path of the native helper: $env:IUH_DRIVERCTL, else ..\..\bin next to this module (source, pip and frozen layouts). #>
    if ($env:IUH_DRIVERCTL -and (Test-Path -LiteralPath $env:IUH_DRIVERCTL)) { return $env:IUH_DRIVERCTL }
    $p = Join-Path $PSScriptRoot '..\..\bin\iuh-driverctl.exe'
    if (Test-Path -LiteralPath $p) { return (Resolve-Path -LiteralPath $p).Path }
    return $null
}

function Get-IuhAppleUsbDevice {
    <# Present Apple USB device nodes with their bound driver service and INF. Read-only. #>
    [CmdletBinding()] param()
    $ctl = Get-IuhDriverCtl
    if ($ctl) { return @(& $ctl list | ConvertFrom-Json) }
    Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -like 'USB\VID_05AC*' } |
        ForEach-Object {
            [pscustomobject]@{
                InstanceId   = $_.InstanceId
                Service      = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Service -ErrorAction SilentlyContinue).Data
                DriverInf    = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_DriverInfPath -ErrorAction SilentlyContinue).Data
                FriendlyName = $_.FriendlyName
                Status       = "$($_.Status)"
            }
        }
}

function Test-IuhRecoveryParent([string]$InstanceId) {
    $InstanceId.StartsWith($script:RecoveryPrefix, [StringComparison]::OrdinalIgnoreCase) -and ($InstanceId -notmatch '&MI_')
}

function Get-IuhWinUsbPackage {
    <# libwdi (Zadig) packages in the driver store that target the Recovery Mode device. Read-only. #>
    [CmdletBinding()] param()
    Get-ChildItem "$env:WINDIR\INF\oem*.inf" -ErrorAction SilentlyContinue | ForEach-Object {
        $head = Get-Content -LiteralPath $_.FullName -TotalCount 200 -ErrorAction SilentlyContinue | Out-String
        if ($head -match 'libwdi' -and $head -match 'VID_05AC&PID_1281') {
            [pscustomobject]@{ PublishedName = $_.Name; InfPath = $_.FullName }
        }
    }
}

function Add-IuhJournalEntry {
    <# Appends one JSON line to the local driver journal. #>
    param([Parameter(Mandatory)][string]$Journal, [Parameter(Mandatory)][hashtable]$Entry)
    $Entry['time'] = (Get-Date).ToString('o')
    ($Entry | ConvertTo-Json -Compress) | Out-File -LiteralPath $Journal -Append -Encoding utf8
}

function Get-IuhJournal([Parameter(Mandatory)][string]$Journal) {
    if (-not (Test-Path -LiteralPath $Journal)) { return @() }
    @(Get-Content -LiteralPath $Journal -Encoding utf8 | Where-Object { $_.Trim() } | ForEach-Object { $_ | ConvertFrom-Json })
}

function Set-IuhWinUsbOnInstance {
    <# Binds the given INF to exactly one Recovery Mode composite instance and journals the previous driver. Requires elevation. #>
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory)][string]$InstanceId, [Parameter(Mandatory)][string]$InfPath,
          [Parameter(Mandatory)][string]$Journal)
    if (-not (Test-IuhRecoveryParent $InstanceId)) { throw "Refused: the instance is not the Recovery Mode composite device." }
    if (-not (Test-IuhAdmin)) { throw 'Administrator rights are required.' }
    $ctl = Get-IuhDriverCtl
    if (-not $ctl) { throw 'The native helper iuh-driverctl.exe is missing. No driver was changed.' }
    $before = Get-IuhAppleUsbDevice | Where-Object { $_.InstanceId -eq $InstanceId } | Select-Object -First 1
    if (-not $before) { throw 'The device instance is not present.' }
    if ($before.Service -eq 'WinUSB') { return 0 }
    if ($PSCmdlet.ShouldProcess('Recovery Mode device', 'Bind WinUSB')) {
        Add-IuhJournalEntry -Journal $Journal -Entry @{ action = 'bind'; state = 'pending'; instance = $InstanceId;
            before_service = "$($before.Service)"; before_inf = "$($before.DriverInf)"; inf = (Split-Path $InfPath -Leaf) }
        & $ctl install --instance $InstanceId --inf $InfPath | Out-Null
        $rc = $LASTEXITCODE
        Add-IuhJournalEntry -Journal $Journal -Entry @{ action = 'bind'; state = $(if ($rc -eq 0) { 'done' } else { 'failed' });
            instance = $InstanceId; rc = $rc }
        return $rc
    }
}

function Undo-IuhBinding {
    <#
      Undoes every binding recorded in the journal that was not undone yet:
      1. device present and on WinUSB -> iuh-driverctl rollback (DiRollbackDriver to the previous driver);
      2. otherwise, or if rollback fails -> pnputil /remove-device (Windows re-detects it with its default driver
         the next time it is connected).
      Driver packages are not touched. Requires elevation.
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory)][string]$Journal)
    if (-not (Test-IuhAdmin)) { throw 'Administrator rights are required.' }
    $entries = Get-IuhJournal $Journal
    $bound = @($entries | Where-Object { $_.action -eq 'bind' -and $_.state -in 'pending', 'done' } | ForEach-Object { $_.instance } | Select-Object -Unique)
    $undone = @($entries | Where-Object { $_.action -eq 'undo' -and $_.state -eq 'done' } | ForEach-Object { $_.instance })
    $ctl = Get-IuhDriverCtl
    $failed = 0
    foreach ($instance in $bound) {
        if ($instance -in $undone) { continue }
        if (-not (Test-IuhRecoveryParent $instance)) { continue }
        if (-not $PSCmdlet.ShouldProcess('Recovery Mode device', 'Undo WinUSB binding')) { continue }
        $method = 'none'; $rc = 1
        $present = Get-IuhAppleUsbDevice | Where-Object { $_.InstanceId -eq $instance } | Select-Object -First 1
        if ($present -and $present.Service -ne 'WinUSB') { $method = 'already-default'; $rc = 0 }
        elseif ($present -and $ctl) {
            & $ctl rollback --instance $instance | Out-Null; $rc = $LASTEXITCODE; $method = 'rollback'
        }
        if ($rc -ne 0) {
            pnputil /remove-device "$instance" | Out-Null; $rc = $LASTEXITCODE; $method = 'remove-device'
        }
        Add-IuhJournalEntry -Journal $Journal -Entry @{ action = 'undo'; state = $(if ($rc -eq 0) { 'done' } else { 'failed' });
            instance = $instance; method = $method; rc = $rc }
        if ($rc -ne 0) { $failed++ }
    }
    return $failed
}

function Remove-IuhWinUsbPackage {
    <# Removes the named libwdi packages for 05AC:1281 only. Never called implicitly. Requires elevation. #>
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory)][string[]]$PublishedName)
    if (-not (Test-IuhAdmin)) { throw 'Administrator rights are required.' }
    $allowed = @(Get-IuhWinUsbPackage | ForEach-Object { $_.PublishedName })
    $failed = 0
    foreach ($name in $PublishedName) {
        if ($name -notin $allowed) { Write-Warning "Skipping ${name}: not a libwdi package for 05AC:1281."; $failed++; continue }
        if ($PSCmdlet.ShouldProcess($name, 'pnputil /delete-driver /uninstall')) {
            pnputil /delete-driver $name /uninstall | Out-Null
            if ($LASTEXITCODE -ne 0) { $failed++ }
        }
    }
    return $failed
}

Export-ModuleMember -Function Test-IuhAdmin, Get-IuhDriverCtl, Get-IuhAppleUsbDevice, Test-IuhRecoveryParent,
    Get-IuhWinUsbPackage, Set-IuhWinUsbOnInstance, Add-IuhJournalEntry, Get-IuhJournal, Undo-IuhBinding,
    Remove-IuhWinUsbPackage
