$ErrorActionPreference='Continue'
$guid = [guid]::NewGuid().ToString('N')
$profile = Join-Path $env:TEMP "edge_$guid"
$tmpshot = Join-Path $env:TEMP "shots_chk_$guid"
New-Item -ItemType Directory -Force -Path $profile | Out-Null
New-Item -ItemType Directory -Force -Path $tmpshot | Out-Null
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$base = "C:/Users/ADMINI~1/AppData/Local/Temp/console_v15b/index.html"
$png = Join-Path $tmpshot "modal-chk.png"
$args = @("--headless=new", "--user-data-dir=$profile", "--disable-gpu", "--hide-scrollbars", "--window-size=1440,900", "--virtual-time-budget=8000", "--screenshot=$png", "file:///$base#modal")
$p = Start-Process -FilePath "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList $args -PassThru -NoNewWindow
$p.WaitForExit()
if(Test-Path $png){ "shot ok $((Get-Item $png).Length) bytes"; Write-Output "DIR=$tmpshot" } else { "shot FAIL" }
