$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$version = Get-Content windows/version.json -Raw | ConvertFrom-Json
foreach ($name in @('Praktix.exe', 'PraktixShell.dll')) {
    $file = Join-Path 'dist/Praktix' $name
    $metadata = (Get-Item $file).VersionInfo
    if ($metadata.ProductName -ne $version.product_name -or
        $metadata.ProductVersion -ne $version.version -or
        $metadata.FileVersion -ne $version.file_version -or
        $metadata.CompanyName -ne $version.company_name -or
        $metadata.OriginalFilename -ne $name) {
        throw "Metadata produk/versi tidak sesuai: $name"
    }

}
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { throw 'Inno Setup 6 tidak ditemukan' }
& $iscc "/DAppVersion=$($version.version)" "/DAppFileVersion=$($version.file_version)" windows/installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Build installer gagal' }
$installer = Get-Item "dist/Praktix-$($version.version)-Windows-x64-Setup.exe"
$installer.VersionInfo | Select-Object ProductName, ProductVersion, FileVersion, CompanyName | ConvertTo-Json | Write-Host
# Inno Setup keeps fixed-width VERSIONINFO strings padded with spaces.
if ($installer.VersionInfo.ProductName.Trim() -ne $version.product_name -or
    $installer.VersionInfo.ProductVersion.Trim() -ne $version.version -or
    $installer.VersionInfo.FileVersion.Trim() -ne $version.file_version -or
    $installer.VersionInfo.CompanyName.Trim() -ne $version.company_name) {
    throw 'Metadata installer tidak sesuai'
}
python windows/smoke_test.py
if ($LASTEXITCODE -ne 0) { throw 'Pengujian installer gagal' }
