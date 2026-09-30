$ErrorActionPreference = "Continue"
$ops = @(
  @("replace", "doxcnZT9CGuCjZay85BdqdRQPiw", "c1"),
  @("replace", "doxcnN3KEzN5iqcbU7gzOhpHQDf", "c2"),
  @("replace", "doxcnuU5YvAU5gzgWiZy1uxon6L", "c3"),
  @("insert", "doxcnOyCZzt5lURkMIxb16w6XZg", "c4"),
  @("replace", "doxcnLUJ2b3TOnLCHzVzfau6c8e", "c5"),
  @("replace", "doxcn3M5P6GHjJZjKsH3GAN9iUh", "c6"),
  @("replace", "doxcnoL03OD4NWcYs2RfkkQp8Eb", "c7"),
  @("replace", "doxcn4WeUXd3Wfg8PHNF685PDLh", "c8"),
  @("replace", "doxcn38oSj1TLI8Fk1RDJRoDENh", "c9"),
  @("replace", "doxcnUpT0CP9nJH6uDjArf3g6Af", "c10"),
  @("replace", "doxcnyOcNgecxDokriapjrAk5vb", "c11"),
  @("replace", "doxcnNB7DeAJIgw5I8jhVyJckhf", "c12"),
  @("replace", "doxcno0w0GRxwOMTFuzjIqGsOFd", "c13")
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
