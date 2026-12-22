#!/usr/bin/env bash
# Instalador do EasyMeeter. Não pede senha de administrador: só mexe na sua pasta pessoal.
#   instalar ou atualizar:  curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash
#   remover:                curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash -s -- --remover
set -euo pipefail

REPO=ThiagoTodeschini/easymeeter
EE=com.github.wwmm.easyeffects
DADOS=${XDG_DATA_HOME:-$HOME/.local/share}
CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}
DESTINO=$DADOS/easymeeter
ATALHO=$DADOS/applications/easymeeter.desktop
ICONE=$DADOS/icons/hicolor/scalable/apps/easymeeter.svg
COMANDO=$HOME/.local/bin/easymeeter
INICIO=$CONFIG/autostart/easymeeter-easyeffects.desktop
TEMP=

case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in pt*) PT=1 ;; *) PT=0 ;; esac
diz() { if [ "$PT" = 1 ]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi; }
passo() { printf '\033[1;32m==>\033[0m '; diz "$1" "$2"; }
erro() { printf '\033[1;31mx\033[0m ' >&2; diz "$1" "$2" >&2; exit 1; }
limpa() { if [ -n "$TEMP" ]; then rm -rf "$TEMP"; fi; }

maior() { sed -n 's/[^0-9]*\([0-9][0-9]*\).*/\1/p' | head -n 1; }
tem_flatpak_ee() { command -v flatpak >/dev/null && flatpak info "$EE" >/dev/null 2>&1; }
tem_nativo_ee() {
  command -v easyeffects >/dev/null || return 1
  local v; v=$(QT_QPA_PLATFORM=offscreen timeout 15 easyeffects --version 2>/dev/null | maior || true)
  [ "${v:-0}" -ge 8 ]
}

tem_pyside() { "$1" -c 'import PySide6.QtWidgets, PySide6.QtNetwork' 2>/dev/null; }

confere_sistema() {  # junta tudo o que falta em um comando só
  local falta=() pacotes=() gerente peca comando
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || falta+=(python)
  if ! tem_pyside python3 && ! python3 -c 'import ensurepip' 2>/dev/null; then falta+=(venv); fi
  { command -v pactl && command -v parec; } >/dev/null || falta+=(som)
  if [ "$SEM_EE" = 0 ] && ! command -v flatpak >/dev/null && ! tem_nativo_ee; then falta+=(flatpak); fi
  if [ "${#falta[@]}" = 0 ]; then return; fi

  for gerente in apt dnf zypper pacman; do if command -v "$gerente" >/dev/null; then break; fi; done
  for peca in "${falta[@]}"; do
    case "$peca:$gerente" in
      venv:apt) pacotes+=(python3-venv) ;;
      python:pacman|venv:pacman) pacotes+=(python) ;;
      python:*|venv:*) pacotes+=(python3) ;;
      som:pacman) pacotes+=(libpulse) ;;
      som:*) pacotes+=(pulseaudio-utils) ;;
      *) pacotes+=("$peca") ;;
    esac
  done
  if [ "$gerente" = pacman ]; then comando="sudo pacman -S --needed ${pacotes[*]}"; else comando="sudo $gerente install ${pacotes[*]}"; fi
  erro "Faltam programas do sistema. Rode este comando e depois repita a instalação:

    $comando
" "Some system programs are missing. Run this command and then install again:

    $comando
"
}

prepara_easyeffects() {
  if tem_flatpak_ee; then
    if [ "$(LC_ALL=C flatpak info "$EE" | sed -n 's/^ *Version: *//p' | maior)" -lt 8 ]; then
      passo "Atualizando o Easy Effects..." "Updating Easy Effects..."
      flatpak update -y --noninteractive "$EE"
    fi
  elif ! tem_nativo_ee; then
    passo "Instalando o Easy Effects pelo Flathub (pode baixar algumas centenas de MB)..." \
          "Installing Easy Effects from Flathub (it may download a few hundred MB)..."
    flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install --user -y --noninteractive flathub "$EE" || erro \
      "O Easy Effects não foi instalado. Tente de novo, ou instale pela loja de aplicativos do seu sistema e repita." \
      "Easy Effects was not installed. Try again, or install it from your system's app store and repeat."
  fi
}

abre_com_o_sistema() {  # sem o Easy Effects aberto, o microfone sai sem tratamento
  if compgen -G "$CONFIG/autostart/*easyeffects*.desktop" >/dev/null; then return; fi
  local abrir="easyeffects --service-mode --hide-window"
  if tem_flatpak_ee; then abrir="flatpak run --command=easyeffects $EE --service-mode --hide-window"; fi
  mkdir -p "$CONFIG/autostart"
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Easy Effects (EasyMeeter)' "Exec=$abrir" \
    "Icon=$EE" 'X-GNOME-Autostart-enabled=true' > "$INICIO"
}

remove() {
  rm -rf "$DESTINO" "$CONFIG/easymeeter"
  rm -f "$ATALHO" "$ICONE" "$COMANDO" "$INICIO" \
    "$DADOS/easyeffects/input/EasyMeeter.json" "$HOME/.var/app/$EE/data/easyeffects/input/EasyMeeter.json"
  passo "EasyMeeter removido. O Easy Effects continua instalado." "EasyMeeter removed. Easy Effects is still installed."
}

instala() {
  local origem python
  confere_sistema
  if [ "$SEM_EE" = 0 ]; then prepara_easyeffects; fi

  origem=$(cd "$(dirname "${BASH_SOURCE[0]:-/}")" && pwd)
  if [ ! -f "$origem/easymeeter.py" ]; then
    passo "Baixando o EasyMeeter..." "Downloading EasyMeeter..."
    TEMP=$(mktemp -d); origem=$TEMP
    curl -fsSL "https://github.com/$REPO/releases/latest/download/easymeeter.tar.gz" | tar -xz -C "$TEMP" --strip-components=1
  fi

  mkdir -p "$DESTINO"
  if tem_pyside python3; then
    python=$(command -v python3); rm -rf "$DESTINO/venv"
  else
    python=$DESTINO/venv/bin/python3
    if ! tem_pyside "$python"; then
      passo "Baixando o PySide6, que desenha a janela (uns 100 MB)..." "Downloading PySide6, which draws the window (about 100 MB)..."
      python3 -m venv --clear "$DESTINO/venv"
      "$python" -m pip install --quiet --disable-pip-version-check PySide6-Essentials
    fi
  fi

  install -Dm755 "$origem/easymeeter.py" "$DESTINO/easymeeter.py"
  install -Dm644 "$origem/easymeeter.svg" "$ICONE"
  mkdir -p "$(dirname "$COMANDO")" "$(dirname "$ATALHO")"
  printf '#!/bin/sh\nexec "%s" "%s" "$@"\n' "$python" "$DESTINO/easymeeter.py" > "$COMANDO"
  chmod 755 "$COMANDO"
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=EasyMeeter' \
    'Comment=Microphone strip for Easy Effects' 'Comment[pt_BR]=Faixa de microfone para o Easy Effects' \
    "Exec=\"$COMANDO\"" 'Icon=easymeeter' 'Categories=AudioVideo;Audio;Mixer;' \
    'Keywords=microphone;microfone;voice;voz;equalizer;easyeffects;' 'StartupWMClass=easymeeter' > "$ATALHO"
  if [ "$SEM_EE" = 0 ]; then abre_com_o_sistema; fi
  if command -v update-desktop-database >/dev/null; then update-desktop-database -q "$DADOS/applications" 2>/dev/null || true; fi

  "$COMANDO" --version >/dev/null || erro "O EasyMeeter não abriu. Abra um pedido em https://github.com/$REPO/issues" \
    "EasyMeeter did not start. Please open an issue at https://github.com/$REPO/issues"
  passo "Pronto! Abra o EasyMeeter no menu de aplicativos." "Done! Open EasyMeeter from your app menu."
  diz "    No Discord, escolha \"Easy Effects Source\" como microfone." "    In Discord, pick \"Easy Effects Source\" as your microphone."
}

main() {
  SEM_EE=0; local remover=0
  for a in "$@"; do
    case "$a" in
      --remover|--uninstall) remover=1 ;;
      --sem-easyeffects|--no-easyeffects) SEM_EE=1 ;;
      *) erro "Opção desconhecida: $a" "Unknown option: $a" ;;
    esac
  done
  if [ "$(id -u)" = 0 ]; then erro "Rode sem sudo, com o seu usuário normal." "Run it without sudo, as your normal user."; fi
  trap limpa EXIT
  if [ "$remover" = 1 ]; then remove; else instala; fi
}

main "$@"
