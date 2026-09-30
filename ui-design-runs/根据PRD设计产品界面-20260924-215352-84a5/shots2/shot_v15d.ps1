$ErrorActionPreference='Continue'
$guid = [guid]::NewGuid().ToString('N')
$profile = Join-Path $env:TEMP "edge_$guid"
$tmpshot = Join-Path $env:TEMP "shots_v15_$guid"
New-Item -ItemType Directory -Force -Path $profile | Out-Null
New-Item -ItemType Directory -Force -Path $tmpshot | Out-Null

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

$base = "C:/Users/ADMINI~1/AppData/Local/Temp/console_v15_shot/index.html"

function Shot($hash, $name){
  $url = "file:///$base#$hash"
  $png = Join-Path $tmpshot "$name.png"
  $args = @("--headless=new", "--user-data-dir=$profile", "--disable-gpu", "--hide-scrollbars", "--window-size=1440,900", "--virtual-time-budget=8000", "--screenshot=$png", $url)
  $p = Start-Process -FilePath "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList $args -PassThru -NoNewWindow
  $p.WaitForExit()
  if(Test-Path $png){ "shot ok  $name  $((Get-Item $png).Length) bytes" } else { "shot FAIL $name" }
}

Shot "v-tasks"      "tasks-v15"
Shot "v-tasks-open" "tasks-open-v15"
Shot "v-dialog"     "dialog-v15"
Shot "modal"        "modal-v15"
Write-Output "TMPDIR=$tmpshot"
