$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$bin='E:/keil5/MDK5/ARM/ARMCLANG/bin'
foreach ($target in 'dry','flash','legacy') {
  $out="a12_$target"
  $base='0x08000000'
  $options=@('-DV04D_A12=1')
  if ($target -eq 'dry') {$options+='-DA12_DRY=1';$base='0x20001000'}
  if ($target -eq 'legacy') {$options=@('-DV04D_FILTERED_MONITOR=1','-DVF_A_LOG=1')}
  & "$bin/armclang.exe" --target=arm-arm-none-eabi -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Oz -fno-builtin -fno-strict-aliasing -ffreestanding -fno-unwind-tables -std=gnu11 -Wall -Wextra -Werror @options -c diag.c -o "$out.o"
  if ($LASTEXITCODE) {throw "compile failed"}
  & "$bin/armlink.exe" --cpu=Cortex-M4 "--ro_base=$base" "--first=$out.o(vectors)" --entry=reset --no_scanlib --map --symbols "--list=$out.map" "$out.o" -o "$out.axf"
  if ($LASTEXITCODE) {throw "link failed"}
  & "$bin/fromelf.exe" --bin "--output=$out.bin" "$out.axf"
  if ($LASTEXITCODE) {throw "binary export failed"}
  & "$bin/fromelf.exe" -c "--output=$out.lst" "$out.axf"
  Get-FileHash -LiteralPath "$out.bin" | Select-Object Hash,Path
}
