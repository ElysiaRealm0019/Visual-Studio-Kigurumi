#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python=../backend/.venv/bin/python
mkdir -p build
if [[ ${1:-} != --package-only ]]; then
  npm --prefix ../frontend run build
  "$python" -m PyInstaller --clean --noconfirm --onedir --name vsk-service \
    --paths ../backend --add-data "$PWD/../backend/app/static/fixtures/kigurumi-candidate-[1-4].webp:app/static/fixtures" \
    --collect-submodules uvicorn --distpath build/dist --workpath build/work --specpath build service.py
fi
"$python" - <<'PY'
from PIL import Image, ImageDraw
logo = Image.open('../frontend/public/logo.png').convert('RGBA').resize((740,740), Image.Resampling.LANCZOS)
icon = Image.new('RGBA', (1024,1024))
ImageDraw.Draw(icon).rounded_rectangle((90,90,934,934), radius=192, fill='#f4f7fc')
icon.alpha_composite(logo, (142,142))
icon.save('build/icon.icns')
PY
if [[ ! -d node_modules/electron/dist/Electron.app ]]; then node node_modules/electron/install.js; fi
node_modules/.bin/electron-builder --mac dir -c.electronDist=node_modules/electron/dist
app="release/mac-arm64/Visual Studio Kigurumi.app"
if [[ $(uname -m) == x86_64 ]]; then app="release/mac/Visual Studio Kigurumi.app"; fi
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
