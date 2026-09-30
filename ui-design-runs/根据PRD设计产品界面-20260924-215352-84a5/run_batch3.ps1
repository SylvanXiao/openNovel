$ErrorActionPreference = "Continue"
$ops = @(
  @("replace", "doxcnBjIndsE9RpvL7EQXV81C5g", "f1"),   # 01 路由表整表
  @("replace", "doxcnVwoveffTmZxdaddYoSmrKn", "f2"),   # IA 三层结构+作用域
  @("replace", "doxcnnmzwXjM4uEOTq7XjLsPxaf", "f3"),   # IA 创作工具 li
  @("replace", "doxcnwm7VcCUOSstFx9eZXcY87g", "f4"),   # IA 团队 li
  @("replace", "doxcnDD7sBhDNPQozZwUXIFCXjg", "f5"),   # IA 设置 p
  @("replace", "doxcnyYlVOZZkxuck2aBdioILEd", "f6"),   # IA 任务中心 li
  @("replace", "doxcnYN3Unr8pwU7sQ41BuqbYVh", "f7"),   # 03 KPI 字段
  @("replace", "doxcnbPcXv8e5dh5rBzHeb6jZ9d", "f8"),   # 03 任务表状态
  @("replace", "doxcnJ8fbibBFK04hbeVrOmd4Tg", "f9"),   # 03 任务中心/对话 p
  @("replace", "doxcniYqWzwqdV3pCUCScXa2x9e", "f10"),  # 05 交互机制
  @("replace", "doxcn7AUlZgMLU3BYOD8lHAp0xd", "f11"),  # 05 弹窗行为
  @("replace", "doxcnyHSAxl1QUiiWnSz9EBtsSd", "f12"),  # 界面 01
  @("replace", "doxcnawlSsorENyDY7H7cxHxKth", "f13"),  # 界面 02a
  @("replace", "doxcnfpzLrTMzPGmKHTJ39yo9He", "f14"),  # 界面 02b
  @("replace", "doxcnZyG1ONiMAMGePk8zScU2rc", "f15"),  # 界面 03
  @("replace", "doxcnxxloXj7wSO5vzAyUAjk1sf", "f16"),  # 界面 04
  @("replace", "doxcnEMezPyo4MAMczMwOHhBzKc", "f17"),  # 界面 05
  @("replace", "doxcniQofhvTL2sb8pkHbDSK7Jf", "f18"),  # 界面 06
  @("replace", "doxcnwRajf82Jxli3NaPix8gXad", "f19")   # 界面 08
)
$i = 0
foreach ($op in $ops) {
  $arg = "@`"$env:TEMP\$($op[2]).txt`""
  $r = lark-cli docs +update --doc M5jTdwOiQomMENxi1b5coX0PnEe --command block_replace --block-id $op[1] --content $arg --as user
  $i++
  $ok = ($r | ConvertFrom-Json).ok
  Write-Output ("{0} {1} -> {2}" -f $i, $op[2], $ok)
}
