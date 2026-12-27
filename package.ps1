$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (!(Test-Path $python)) {
    uv venv --python 3.12 .venv
}
uv pip install --python $python -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python prepare.py
if ($LASTEXITCODE) { throw 'Asset download failed' }
& $python make_icon.py
if ($LASTEXITCODE) { throw 'Icon failed' }
& $python -m PyInstaller --noconfirm --windowed --onedir --name ThePlayer --contents-directory runtime --icon app.ico --add-data "assets:assets" --collect-data langdetect --collect-data faster_whisper --collect-binaries ctranslate2 --collect-binaries av --collect-binaries onnxruntime --copy-metadata tqdm --copy-metadata huggingface_hub --add-binary "libmpv-2.dll:." --exclude-module scipy --exclude-module py7zr --exclude-module imageio_ffmpeg player.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$runtime = ".\dist\ThePlayer\runtime"
Copy-Item -Recurse -Force models "$runtime\models"
New-Item -ItemType Directory -Force "$runtime\gpu" | Out-Null
Copy-Item .venv\Lib\site-packages\nvidia\cublas\bin\cublas*.dll "$runtime\gpu\"
Copy-Item .venv\Lib\site-packages\nvidia_cublas*\licenses\License.txt "$runtime\gpu\"
if (Test-Path README.md) { Copy-Item README.md .\dist\ThePlayer\ }
if (Test-Path docs\theplayer.png) {
    New-Item -ItemType Directory -Force .\dist\ThePlayer\docs | Out-Null
    Copy-Item docs\theplayer.png .\dist\ThePlayer\docs\
    if (Test-Path docs\playback.png) { Copy-Item docs\playback.png .\dist\ThePlayer\docs\ }
}
Write-Host "Ready: $PSScriptRoot\dist\ThePlayer\ThePlayer.exe"
