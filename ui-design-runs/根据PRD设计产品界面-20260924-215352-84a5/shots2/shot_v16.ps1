$ErrorActionPreference='Continue'
$guid = [guid]::NewGuid().ToString('N')
$profile = Join-Path $env:TEMP "edge_$guid"
$tmpshot = Join-Path $env:TEMP "shots_v16_$guid"
New-Item -ItemType Directory -Force -Path $profile | Out-Null
New-Item -ItemType Directory -Force -Path $tmpshot | Out-Null
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$base = "C:/Users/ADMINI~1/AppData/Local/Temp/console_v16/index.html"
function Shot($hash, $out){
  $png = Join-Path $tmpshot $out
  $args = @("--headless=new", "--user-data-dir=$profile", "--disable-gpu", "--hide-scrollbars", "--window-size=1440,900", "--virtual-time-budget=8000", "--screenshot=$png", "file:///$base$hash")
  $p = Start-Process -FilePath "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList $args -PassThru -NoNewWindow
  $p.WaitForExit()
  if(Test-Path $png){ "shot $out ok $((Get-Item $png).Length) bytes" } else { "shot $out FAIL" }
  Start-Sleep -Seconds 2
}
Shot "#" "dash-v16.png"
Shot "#v-tasks-open" "review-v16.png"
Shot "#dmodal" "dmodal-v16.png"
Write-Output "DIR=$tmpshot"