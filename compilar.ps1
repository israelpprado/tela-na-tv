# Recria o icone e recompila som.exe e TelaNaTV.exe (feche o aplicativo antes).
$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing
$ico="$PSScriptRoot\TelaNaTV.ico"; $w=256; $b=New-Object Drawing.Bitmap $w,$w; $g=[Drawing.Graphics]::FromImage($b); $g.SmoothingMode='AntiAlias'
$verde=[Drawing.Color]::FromArgb(46,204,113); $p=New-Object Drawing.Pen $verde,18; $p.LineJoin='Round'; $p.StartCap='Round'; $p.EndCap='Round'
$g.DrawRectangle($p,18,30,220,160); $g.DrawLine($p,78,228,178,228); $g.FillEllipse((New-Object Drawing.SolidBrush $verde),93,75,70,70); $g.Dispose()
$m=New-Object IO.MemoryStream; $s=New-Object IO.BinaryWriter $m; $tam=16,32,48,256
$pngs=foreach($t in $tam){ $r=New-Object Drawing.Bitmap $t,$t; $h=[Drawing.Graphics]::FromImage($r); $h.InterpolationMode='HighQualityBicubic'; $h.DrawImage($b,0,0,$t,$t); $h.Dispose(); $x=New-Object IO.MemoryStream; $r.Save($x,[Drawing.Imaging.ImageFormat]::Png); ,$x.ToArray() }
$s.Write([uint16]0); $s.Write([uint16]1); $s.Write([uint16]$tam.Count); $pos=6+16*$tam.Count
for($i=0;$i -lt $tam.Count;$i++){ $n=[byte]($tam[$i]%256); $s.Write($n); $s.Write($n); $s.Write([uint16]0); $s.Write([uint16]1); $s.Write([uint16]32); $s.Write([uint32]$pngs[$i].Length); $s.Write([uint32]$pos); $pos+=$pngs[$i].Length }
foreach($d in $pngs){ $s.Write([byte[]]$d) }; [IO.File]::WriteAllBytes($ico,$m.ToArray())
$csc='C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /optimize "/out:$PSScriptRoot\som.exe" "$PSScriptRoot\som.cs"; if ($LASTEXITCODE) { throw 'Não consegui compilar som.cs.' }
& $csc /nologo /optimize /target:winexe "/win32icon:$ico" "/out:$PSScriptRoot\TelaNaTV.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll "$PSScriptRoot\TelaNaTV.cs"; if ($LASTEXITCODE) { throw 'Não consegui compilar TelaNaTV.cs. Se o aplicativo estiver aberto, feche e rode de novo.' }
