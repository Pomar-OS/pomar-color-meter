#!/usr/bin/env bash
# Medidor de Cores do Pomar OS (o Medidor de Cores Digital do macOS). Idempotente.
#   /usr/local/bin/macbook-medidor-cores                         o app
#   /usr/local/share/applications/macbook-medidor-cores.desktop  (Apps ▸ Utilitários)
#   /usr/local/share/icons/hicolor/scalable/apps/macbook-medidor-cores.svg
# Usa só python3-pyqt5 e a libX11 (já instaladas). O usuário ($1) é aceito só por padrão: nada é gravado no HOME.
# Uso (root): instalar.sh [usuário]        instalar.sh --remover [usuário]
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
remover=0; [ "${1:-}" = --remover ] && { remover=1; shift; }
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICONE=/usr/local/share/icons/hicolor/scalable/apps/macbook-medidor-cores.svg

if [ $remover = 1 ]; then
  rm -f /usr/local/bin/macbook-medidor-cores "$APPS/macbook-medidor-cores.desktop" "$ICONE"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "medidor-cores: removido"; exit 0
fi

install -Dm755 "$AQUI/medidor_cores.py" /usr/local/bin/macbook-medidor-cores
install -Dm644 "$AQUI/macbook-medidor-cores.desktop" "$APPS/macbook-medidor-cores.desktop"
install -Dm644 "$AQUI/macbook-medidor-cores.svg" "$ICONE"
python3 -m py_compile /usr/local/bin/macbook-medidor-cores
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "medidor-cores: instalado"
