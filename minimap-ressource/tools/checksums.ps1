# Écrit dist\SHA256SUMS.txt (empreintes des installeurs, à publier avec eux).
$dist = Join-Path $PSScriptRoot "..\dist"
$files = Get-ChildItem $dist -File | Where-Object { $_.Extension -in ".exe", ".dmg", ".zip" }
$lines = foreach ($f in $files) { "{0}  {1}" -f (Get-FileHash $f.FullName -Algorithm SHA256).Hash.ToLower(), $f.Name }
[IO.File]::WriteAllLines((Join-Path $dist "SHA256SUMS.txt"), [string[]]$lines)
$lines
