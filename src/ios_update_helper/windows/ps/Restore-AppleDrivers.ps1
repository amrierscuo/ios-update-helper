# Undoes the WinUSB bindings recorded in the journal (rollback per device instance) and, only when
# explicitly requested with -RemovePackages, removes the named libwdi packages for 05AC:1281.
# SPDX-License-Identifier: GPL-3.0-or-later
param(
    [Parameter(Mandatory)][string]$Journal,
    [string]$RemovePackages = ''
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'IosUpdateHelper.Drivers.psd1') -Force
if (-not (Test-IuhAdmin)) { exit 5 }
$failed = Undo-IuhBinding -Journal $Journal -Confirm:$false
if ($RemovePackages) {
    $failed += Remove-IuhWinUsbPackage -PublishedName ($RemovePackages -split ',') -Confirm:$false
}
if ($failed -gt 0) { exit 1 } else { exit 0 }
