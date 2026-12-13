# 윈도우 내장 OCR(en) — 폴더 PNG → 파일명<TAB>x<TAB>y<TAB>w<TAB>h<TAB>줄 글자 (2026-12-13, 1편 winocr.ps1 을 줄 단위로 고침)
param($dir, $out)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait(-1) | Out-Null; $task.Result }
$lang = New-Object Windows.Globalization.Language 'en-US'
$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
$res = New-Object System.Collections.Generic.List[string]
Get-ChildItem $dir -Filter *.png | Sort-Object Name | ForEach-Object {
  $f = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($_.FullName)) ([Windows.Storage.StorageFile])
  $s = Await ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $d = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $b = Await ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $r = Await ($eng.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
  foreach ($ln in $r.Lines) {
    $x0 = 99999; $y0 = 99999; $x1 = 0; $y1 = 0
    foreach ($w in $ln.Words) { $q = $w.BoundingRect; if ($q.X -lt $x0) { $x0 = $q.X }; if ($q.Y -lt $y0) { $y0 = $q.Y }; if ($q.X + $q.Width -gt $x1) { $x1 = $q.X + $q.Width }; if ($q.Y + $q.Height -gt $y1) { $y1 = $q.Y + $q.Height } }
    $res.Add(('{0}	{1}	{2}	{3}	{4}	{5}' -f $_.BaseName, [int]$x0, [int]$y0, [int]($x1 - $x0), [int]($y1 - $y0), $ln.Text))
  }
  $s.Dispose()
}
[IO.File]::WriteAllLines($out, $res, (New-Object Text.UTF8Encoding $false))
