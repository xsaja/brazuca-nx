param([string]$Dir, [string]$Out, [int]$Cols = 7, [int]$W = 160, [int]$H = 256, [string]$Order = "")
Add-Type -AssemblyName System.Drawing
$files = if ($Order) { Get-Content $Order | ForEach-Object { Get-Item (Join-Path $Dir $_) } } else { Get-ChildItem "$Dir\*.bmp" }
$n = @($files).Count; $rows = [math]::Ceiling($n / $Cols)
$b = New-Object System.Drawing.Bitmap ($W * $Cols), (($H + 14) * $rows)
$g = [System.Drawing.Graphics]::FromImage($b); $g.Clear([System.Drawing.Color]::Magenta)
$font = New-Object System.Drawing.Font "Arial", 8
$i = 0
foreach ($f in $files) {
  $im = [System.Drawing.Image]::FromFile($f.FullName)
  $x = ($i % $Cols) * $W; $y = [math]::Floor($i / $Cols) * ($H + 14)
  $g.DrawImage($im, $x, $y + 14, $W, $H); $g.DrawString("$i", $font, [System.Drawing.Brushes]::White, $x, $y)
  $im.Dispose(); $i++
}
$b.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
