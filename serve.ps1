# THE GOVERNOR - tiny local web server (no install needed).
# The slit-scan needs the page served over http, not opened as a file.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$port = 8000
$l = New-Object System.Net.HttpListener
$l.Prefixes.Add("http://localhost:$port/")
try { $l.Start() } catch { Write-Host "Port $port is busy - is another copy already running?"; Read-Host "Press Enter to close"; exit }
Write-Host ""
Write-Host "  THE GOVERNOR is running at  http://localhost:$port/"
Write-Host "  Keep this window open while you watch. Close it to stop."
Write-Host ""
Start-Process "http://localhost:$port/"
$mime = @{ '.html'='text/html; charset=utf-8'; '.js'='text/javascript'; '.css'='text/css'; '.mp4'='video/mp4';
           '.png'='image/png'; '.jpg'='image/jpeg'; '.svg'='image/svg+xml'; '.json'='application/json' }
while ($l.IsListening) {
  $ctx = $l.GetContext(); $req = $ctx.Request; $res = $ctx.Response
  $fs = $null
  try {
    $rel = [Uri]::UnescapeDataString($req.Url.AbsolutePath).TrimStart('/')
    if ($rel -eq '') { $rel = 'index.html' }
    $full = [IO.Path]::GetFullPath((Join-Path $root $rel))
    if (-not $full.StartsWith($root) -or -not (Test-Path -LiteralPath $full -PathType Leaf)) { $res.StatusCode = 404; continue }
    $ext = [IO.Path]::GetExtension($full).ToLower()
    if ($mime.ContainsKey($ext)) { $res.ContentType = $mime[$ext] } else { $res.ContentType = 'application/octet-stream' }
    $res.AddHeader('Accept-Ranges','bytes'); $res.AddHeader('Cache-Control','no-cache')
    $fs = [IO.File]::OpenRead($full); $len = $fs.Length; $start = [int64]0; $end = $len - 1
    $range = $req.Headers['Range']
    if ($range -and $range -match 'bytes=(\d*)-(\d*)') {
      if ($matches[1]) { $start = [int64]$matches[1] }
      if ($matches[2]) { $end = [int64]$matches[2] }
      if ($end -ge $len) { $end = $len - 1 }
      $res.StatusCode = 206; $res.AddHeader('Content-Range', "bytes $start-$end/$len")
    }
    $count = $end - $start + 1; $res.ContentLength64 = $count
    [void]$fs.Seek($start, 'Begin')
    $buf = New-Object byte[] 262144; $left = $count
    while ($left -gt 0) {
      $n = $fs.Read($buf, 0, [int][Math]::Min([int64]$buf.Length, $left)); if ($n -le 0) { break }
      $res.OutputStream.Write($buf, 0, $n); $left -= $n
    }
  } catch { } finally { if ($fs) { $fs.Close() }; try { $res.Close() } catch { } }
}
