#!/bin/sh
set -eu

versao=8.24.3
case "$(uname -s):$(uname -m)" in
  Linux:x86_64) alvo=linux_x64; esperado=9991e0b2903da4c8f6122b5c3186448b927a5da4deef1fe45271c3793f4ee29c ;;
  Linux:aarch64|Linux:arm64) alvo=linux_arm64; esperado=5f2edbe1f49f7b920f9e06e90759947d3c5dfc16f752fb93aaafc17e9d14cf07 ;;
  Darwin:x86_64) alvo=darwin_x64; esperado=41c44ae8ad1d6eef57d4526ad0fd67d8129eee9a856f55c2b3b9395fd3d9ec0f ;;
  Darwin:arm64) alvo=darwin_arm64; esperado=b90f13bb8c90ab72083d9b0c842e39dafb82c0e5c3f872f407366b7a58909013 ;;
  *) printf '%s\n' 'Plataforma não contemplada pelo instalador. Instale a versão oficial do Gitleaks.'; exit 1 ;;
esac
destino=${1:-"$HOME/.local/bin"}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT HUP INT TERM
curl -fsSL --retry 2 "https://github.com/gitleaks/gitleaks/releases/download/v$versao/gitleaks_${versao}_${alvo}.tar.gz" -o "$tmp/gitleaks.tar.gz"
python3 - "$tmp/gitleaks.tar.gz" "$esperado" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys

if sha256(Path(sys.argv[1]).read_bytes()).hexdigest() != sys.argv[2]:
    sys.exit("Integridade do pacote do Gitleaks não confirmada.")
PY
tar xzf "$tmp/gitleaks.tar.gz" -C "$tmp" gitleaks
mkdir -p "$destino"
install -m 755 "$tmp/gitleaks" "$destino/gitleaks"
