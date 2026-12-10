$py = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $py) { Write-Host "[!] pythonw not found"; exit 1 }
$dir = $PSScriptRoot
$script = Join-Path $dir "kubik_sender.py"
$lnk = Join-Path ([Environment]::GetFolderPath("Startup")) "KubikLimitov.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $py
$s.Arguments = "`"$script`""
$s.WorkingDirectory = $dir
$s.Save()
Start-Process $py -ArgumentList "`"$script`"" -WorkingDirectory $dir
Write-Host "[ok] Autostart installed, running in background"
