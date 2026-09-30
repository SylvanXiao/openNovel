$ErrorActionPreference='Stop'
$base = "C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\console\index.html"
$out  = "C:\Users\Administrator\Documents\BaiduSyncdisk\project\my-project\OpenNovel\ui-design-runs\根据PRD设计产品界面-20260924-215352-84a5\shots2"
$guid = [guid]::NewGuid().ToString('N')
$profile = Join-Path $env:TEMP "edge_$guid"
New-Item -ItemType Directory -Force -Path $profile | Out-Null

# 结束系统 msedge（无头模式冲突），随后独立 profile
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

function Shot([string]$hash,[string]$name){
  $url = "file:///$($base.Replace('\','/'))#$hash"
  $png = Join-Path $out "$name.png"
  $args = @(
    "--headless=new",
    "--user-data-dir=$profile",
    "--disable-gpu",
    "--hide-scrollbars",
    "--window-size=1440,900",
    "--virtual-time-budget=8000",
    "--screenshot=$png",
    $url
  )
  $p = Start-Process -FilePath "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -ArgumentList $args -PassThru -NoNewWindow
  $p.WaitForExit()
  if(Test-Path $png){ "shot ok  $name  $((Get-Item $png).Length) bytes" } else { "shot FAIL $name" }
}

Shot "v-tasks"     "tasks-v15"
Shot "v-tasks-open" "tasks-open-v15"
Shot "v-dialog"    "dialog-v15"
Shot "modal"       "modal-v15"
