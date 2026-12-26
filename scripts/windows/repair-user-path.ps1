# Rebuild the user PATH from this window's PATH after it was overwritten by mistake.
# Run it from a PowerShell window that was opened BEFORE the user PATH was overwritten:
# that window still holds the old value (machine PATH + user PATH) in memory.
#
#   powershell -ExecutionPolicy Bypass -File scripts/windows/repair-user-path.ps1

$machine = @([Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';' |
    Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\').ToLower() })
$current = [Environment]::GetEnvironmentVariable('Path', 'User')

$recovered = @()
foreach ($entry in ($env:Path -split ';')) {
    if (-not $entry -or $entry -eq 'p') { continue }
    if ($machine -contains $entry.TrimEnd('\').ToLower()) { continue }
    if ($entry -like '*\.venv\Scripts*') { continue }   # an activated venv, not a PATH entry
    if ($recovered -notcontains $entry) { $recovered += $entry }
}

if (-not $recovered) {
    Write-Host 'Nothing to recover: this window was opened after the PATH was overwritten.'
    exit 1
}

$backup = Join-Path $env:USERPROFILE 'user-path-before-repair.txt'
Set-Content -Path $backup -Value $current -Encoding utf8
[Environment]::SetEnvironmentVariable('Path', ($recovered -join ';'), 'User')

Write-Host 'User PATH restored with these folders:'
$recovered | ForEach-Object { Write-Host "  $_" }
Write-Host "The broken value was saved to $backup"
