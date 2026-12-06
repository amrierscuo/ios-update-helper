@{
    RootModule        = 'IosUpdateHelper.Drivers.psm1'
    ModuleVersion     = '0.2.0'
    GUID              = '5b1d7c8e-2f4a-4c3e-9a51-7f0e8d6b2a10'
    Author            = 'iOS Update Helper contributors'
    Description       = 'Apple USB driver helpers for iOS updates on Windows: per-instance WinUSB binding for Recovery Mode with a rollback journal.'
    PowerShellVersion = '5.1'
    FunctionsToExport = @('Test-IuhAdmin', 'Get-IuhDriverCtl', 'Get-IuhAppleUsbDevice', 'Test-IuhRecoveryParent',
                          'Get-IuhWinUsbPackage', 'Set-IuhWinUsbOnInstance', 'Add-IuhJournalEntry',
                          'Get-IuhJournal', 'Undo-IuhBinding', 'Remove-IuhWinUsbPackage')
    PrivateData       = @{ PSData = @{ LicenseUri = 'https://www.gnu.org/licenses/gpl-3.0.html' } }
}
