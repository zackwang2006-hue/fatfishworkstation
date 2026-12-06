$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$assetPath = Join-Path $PSScriptRoot '../assets'
[System.IO.Directory]::CreateDirectory($assetPath) | Out-Null
$bitmap = New-Object System.Drawing.Bitmap 128,128
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$background = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255,35,99,119))
$whale = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255,192,243,238))
$eye = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255,35,99,119))
$graphics.FillEllipse($background,2,2,124,124)
$graphics.FillEllipse($whale,25,52,71,43)
$points = [System.Drawing.Point[]]@((New-Object System.Drawing.Point 85,75),(New-Object System.Drawing.Point 113,47),(New-Object System.Drawing.Point 112,80),(New-Object System.Drawing.Point 94,89))
$graphics.FillPolygon($whale,$points)
$graphics.FillEllipse($eye,40,65,7,7)
$pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(255,192,243,238)),5
$graphics.DrawArc($pen,43,30,20,22,180,100)
$graphics.DrawArc($pen,62,28,20,22,255,95)
$bitmap.Save((Join-Path $assetPath 'icon.png'),[System.Drawing.Imaging.ImageFormat]::Png)
$icon = [System.Drawing.Icon]::FromHandle($bitmap.GetHicon())
$stream = [System.IO.File]::Create((Join-Path $assetPath 'icon.ico'))
$icon.Save($stream)
$stream.Close()
$graphics.Dispose(); $bitmap.Dispose(); $background.Dispose(); $whale.Dispose(); $eye.Dispose(); $pen.Dispose()
