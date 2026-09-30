$ErrorActionPreference='Continue'
$doc = "M5jTdwOiQomMENxi1b5coX0PnEe"

function Upd($block, $href){
  $content = "<img href=`"$href`"/>"
  $tmp = Join-Path $env:TEMP ("img_" + [guid]::NewGuid().ToString('N') + ".txt")
  [System.IO.File]::WriteAllText($tmp, $content, (New-Object Text.UTF8Encoding $false))
  $r = lark-cli docs +update --doc $doc --command block_replace --block-id $block --content "@`"$tmp`"" --as user
  $j = $r | ConvertFrom-Json
  "upd $block -> ok=$($j.ok) result=$($j.data.result) rev=$($j.data.document.revision_id)"
  Remove-Item -Force $tmp -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 3
}

Upd "doxcnia5t17ZkM06HYZ8rpiIfZS" "https://aka.doubaocdn.com/s/UrG8XCvIt8"
Upd "doxcnB3vakvcvawUbiWZ9ikTX1s" "https://aka.doubaocdn.com/s/NVBy6qeqkb"
Upd "doxcnAom9QQ9fEie6RlyZSvGmse" "https://aka.doubaocdn.com/s/zIgmsBAd9s"
Upd "doxcnpAqOWJGxvPt4lWba8AMowc" "https://aka.doubaocdn.com/s/b5My21EKZn"
