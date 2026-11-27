# Installs the woodcut-reel skill into Claude Code (re-run after edits to skill/).
$dest = Join-Path $env:USERPROFILE ".claude\skills\woodcut-reel"
if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Recurse -Force (Join-Path $PSScriptRoot "skill\woodcut-reel\*") $dest
Write-Output "Installed skill to $dest"

python -c "import numpy, cv2, rembg, faster_whisper, soundfile, scipy, PIL" 2>$null
if (-not $?) { python -m pip install numpy opencv-python rembg onnxruntime faster-whisper soundfile scipy pillow }
if (-not (Test-Path (Join-Path $env:USERPROFILE "lemo-opuscar\core\render\video.mjs"))) {
  Write-Output "Lemo-Opuscar library missing: run the lemo-opuscar skill once (its setup.sh clones it to ~/lemo-opuscar)."
}
