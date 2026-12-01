#!/usr/bin/env bash
# Run on the cloud host. All downloads and caches live within this checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-base}
case "$mode" in base|assets|mcp|trompe|all) ;; *) echo "Usage: $0 [base|assets|mcp|trompe|all]" >&2; exit 2 ;; esac
mkdir -p .cache/tmp
export TMPDIR="$PWD/.cache/tmp"
"${BLENDER:-blender}" --background --factory-startup --python-exit-code 1 --python-expr \
  'import bpy; assert bpy.app.background and bpy.app.version >= (4, 3, 0); print(bpy.app.version_string)'
git_checkout() {
  local url=$1 ref=$2 target=$3
  if [[ ! -d "$target/.git" ]]; then
    git init -q "$target"
    git -C "$target" remote add origin "$url"
  fi
  if ! git -C "$target" cat-file -e "$ref^{commit}" 2>/dev/null; then
    git -C "$target" fetch --depth 1 origin "$ref"
  fi
  git -C "$target" checkout -q --detach "$ref"
}
if [[ "$mode" == assets || "$mode" == all ]]; then
  mkdir -p .cache/assets
  catalog_ref=e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea
  hash=b337e526fd6a162013c2984aeec163f5fbb4f717252724dfc3f3458bd51df94b
  if [[ ! -f .cache/assets/water-bottle.glb ]] || ! printf '%s  %s\n' "$hash" .cache/assets/water-bottle.glb | sha256sum -c --status; then
    target=.cache/khronos
    if [[ ! -d "$target/.git" ]]; then
      git init -q "$target"
      git -C "$target" remote add origin https://github.com/KhronosGroup/glTF-Sample-Assets.git
      git -C "$target" sparse-checkout set --cone Models/WaterBottle
    fi
    if ! git -C "$target" cat-file -e "$catalog_ref^{commit}" 2>/dev/null; then
      git -C "$target" fetch --depth 1 --filter=blob:none origin "$catalog_ref"
    fi
    git -C "$target" checkout -q --detach "$catalog_ref"
    cp "$target/Models/WaterBottle/glTF-Binary/WaterBottle.glb" .cache/assets/water-bottle.glb.tmp
    printf '%s  %s\n' "$hash" .cache/assets/water-bottle.glb.tmp | sha256sum -c
    mv .cache/assets/water-bottle.glb.tmp .cache/assets/water-bottle.glb
    cp "$target/Models/WaterBottle/LICENSE.md" .cache/assets/water-bottle-license.md
  fi
  coin_hash=0d3036bc809905d9c6d71f891c226cf8c7a0bd7582731ef0753d0b5e0661d7c3
  if [[ ! -f .cache/assets/kenney-coin.glb ]] || ! printf '%s  %s\n' "$coin_hash" .cache/assets/kenney-coin.glb | sha256sum -c --status; then
    git_checkout https://github.com/kenneyNL/Starter-Kit-3D-Platformer.git 3fa8a04b1c01ab23db43123d4ce814a34c3fc7f0 .cache/kenney
    printf '%s  %s\n' \
      a3fb8f779a6af1cd75e5a02da77a87546ca8a59f6fe52f79f25179c4a68fd0e5 .cache/kenney/models/coin.glb \
      106cf02e0d6dccded6d9f90c2ae6a51eb94c6301645fea159e834c44ed4708a3 .cache/kenney/models/Textures/colormap.png | sha256sum -c
    python3 scripts/embed_coin.py .cache/kenney/models/coin.glb .cache/kenney/models/Textures/colormap.png .cache/assets/kenney-coin.glb.tmp
    printf '%s  %s\n' "$coin_hash" .cache/assets/kenney-coin.glb.tmp | sha256sum -c
    mv .cache/assets/kenney-coin.glb.tmp .cache/assets/kenney-coin.glb
    cp .cache/kenney/README.md .cache/assets/kenney-coin-license.md
  fi
fi
if [[ "$mode" == mcp || "$mode" == all ]]; then
  git_checkout https://github.com/ahujasid/mcp-for-blender.git 76da658ff1de1aa11549df8dcd4975b192b15a30 .cache/mcp-for-blender
  if ! "${BLENDER:-blender}" -b --python-exit-code 1 --python-expr 'import requests'; then
    python3 -m pip install --target .cache/python 'requests==2.32.5'
  fi
fi
if [[ "$mode" == trompe || "$mode" == all ]]; then
  command -v node >/dev/null
  git_checkout https://github.com/patch-gg/trompe.git ba9ef76687f57eef157057c7592d26e59c805992 .cache/trompe
  cp adapters/trompe/browser.ts .cache/trompe/src/worldforge.ts
  cp adapters/trompe/cli.mjs .cache/trompe/scripts/worldforge.mjs
  if [[ ! -d .cache/trompe/node_modules/playwright ]]; then
    npm --prefix .cache/trompe ci
  fi
  if [[ -z "${TROMPE_CHROME:-}" && ! -x .cache/chromium/chromium ]]; then
    if [[ "$(uname -sm)" != 'Linux x86_64' ]]; then
      echo 'Set TROMPE_CHROME to an installed Chromium executable on this platform.' >&2
      exit 1
    fi
    npm install --prefix .cache/browser @sparticuz/chromium@143.0.4
    mkdir -p .cache/chromium
    TMPDIR="$PWD/.cache/chromium" node --input-type=module -e '
      import chromium from "./.cache/browser/node_modules/@sparticuz/chromium/build/esm/index.js";
      console.log(await chromium.executablePath(process.cwd()+"/.cache/browser/node_modules/@sparticuz/chromium/bin"));
    '
  fi
fi
