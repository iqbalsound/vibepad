$ErrorActionPreference = "Stop"

python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python assets/generate_icons.py
pyinstaller --clean --noconfirm packaging/windows/vibepad.spec

Write-Host "Successfully built dist\VibePad-3.0.0-windows-x64.exe"
