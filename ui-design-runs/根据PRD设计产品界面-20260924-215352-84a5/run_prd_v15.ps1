$ErrorActionPreference='Continue'
$doc = "FGvjdEsSTo7gVFxi4APcTEwEnZd"
$dir = Join-Path $env:TEMP "prd_v15"

function Rep($block, $file){
  $content = Join-Path $dir $file
  $r = lark-cli docs +update --doc $doc --command block_replace --block-id $block --content "@`"$content`"" --as user
  $j = $r | ConvertFrom-Json
  "rep $file -> ok=$($j.ok) result=$($j.data.result) rev=$($j.data.document.revision_id)"
  Start-Sleep -Seconds 3
}

function InsAfter($block, $file){
  $content = Join-Path $dir $file
  $r = lark-cli docs +update --doc $doc --command block_insert_after --block-id $block --content "@`"$content`"" --as user
  $j = $r | ConvertFrom-Json
  "ins $file -> ok=$($j.ok) result=$($j.data.result) rev=$($j.data.document.revision_id)"
  Start-Sleep -Seconds 3
}

Rep "doxcn8pe8n1QoYQletjElo8Y3Oh" "g1_ia_p.txt"
Rep "doxcnTAOLxhqYKnXXpihFOP6Ccg" "g4_ia_hdr.txt"
Rep "doxcnRbiCS8WxpUVRZ5PNQ8eapc" "g2_ia_row.txt"
Rep "doxcnJWSdxM6N3HiqUmUacPyvBd" "g3_ia_note.txt"
Rep "doxcn1bXfSLC4ILT8UErigPOUbf" "g5_create_in.txt"
Rep "doxcnSGIhfLQ79a501npzttRnHe" "g6_create_act.txt"
Rep "doxcnSouScioUXD9Fuu5YhSP4nh" "g7_stm.txt"
Rep "doxcn6JV0i45Ebt29VtlVG3yX7b" "g8_dlg.txt"
Rep "doxcnnWjP0HJyaxsGV8xdJEzRcg" "g9_sched.txt"
Rep "doxcnHwmbIwSkboGhHX1pGduedg" "g10_timer.txt"
Rep "doxcno0BhGf9aXQUUufX6f21rHg" "g11_partner.txt"
InsAfter "doxcnprYgXsifHA2DqWEwnkos4w" "g12_review.txt"
