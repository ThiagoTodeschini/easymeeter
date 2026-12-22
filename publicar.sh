#!/usr/bin/env bash
# Só para quem mantém o projeto: publica como release a versão que está em easymeeter.py.
#   1. aumente VERSAO em easymeeter.py e salve no git
#   2. ./publicar.sh "o que mudou"
# Quem já tem o EasyMeeter recebe a versão nova sozinho.
set -euo pipefail
cd "$(dirname "$0")"
NOTAS=${1:?'Uso: ./publicar.sh "o que mudou"'}
VERSAO=$(sed -n "s/^VERSAO = '\(.*\)'/\1/p" easymeeter.py)
if [ -n "$(git status --porcelain)" ]; then echo "Há mudanças que ainda não estão no git."; exit 1; fi
if gh release view "v$VERSAO" >/dev/null 2>&1; then echo "A versão $VERSAO já foi publicada. Aumente VERSAO em easymeeter.py."; exit 1; fi
python3 easymeeter.py --autoteste
TEMP=$(mktemp -d); trap 'rm -rf "$TEMP"' EXIT
git archive --prefix=easymeeter/ -o "$TEMP/easymeeter.tar.gz" HEAD
git archive --prefix=easymeeter/ -o "$TEMP/easymeeter.zip" HEAD
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push origin HEAD:main
gh release create "v$VERSAO" "$TEMP/easymeeter.tar.gz" "$TEMP/easymeeter.zip" --target main --title "EasyMeeter $VERSAO" --notes "$NOTAS"
