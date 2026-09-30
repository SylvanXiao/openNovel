$ErrorActionPreference = "Continue"
$ops = @(
  @("replace", "doxcnSQMBsldULeyiQMdD9HuzNf", "e1"),
  @("replace", "doxcnNlrvZkA9SxMddP5r0QwMtf", "e2"),
  @("insert",  "doxcnsOn9J3EK3h45q1SwmjuH1f", "e3"),
  @("replace", "doxcn1gh1e3uDmZI1RmTvLHrOPb", "e4"),
  @("replace", "doxcnls4psBv07wokKcqiGK18ad", "e5"),
  @("insert",  "doxcnlqRCbJYgNolRFzmSZ8a5Ie", "e6")
)
$i = 0
foreach ($op in $ops) {
  $cmd = if ($op[0] -eq "insert") { "block_insert_after" } else { "block_replace" }
  $arg = "@`"$env:TEMP\$($op[2]).txt`""
  $r = lark-cli docs +update --doc M5jTdwOiQomMENxi1b5coX0PnEe --command $cmd --block-id $op[1] --content $arg --as user
  $i++
  $ok = ($r | ConvertFrom-Json).ok
  Write-Output ("{0} {1} {2} -> {3}" -f $i, $op[2], $op[0], $ok)
}
