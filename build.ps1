$ErrorActionPreference = "Stop"

python -m pip install -r requirements-dev.txt

$name = "影图工厂"
$args = @(
    "--noconfirm",
    "--onefile",
    "--windowed",
    "--name", $name,
    "--collect-all", "customtkinter",
    "--collect-data", "tkinterdnd2",
    "--collect-data", "imageio_ffmpeg",
    "--exclude-module", "matplotlib",
    "--exclude-module", "scipy",
    "--exclude-module", "pandas",
    "confuse_image_gui.py"
)

python -m PyInstaller @args

Write-Host "Built: dist\$name.exe"
