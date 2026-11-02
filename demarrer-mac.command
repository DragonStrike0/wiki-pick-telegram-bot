#!/bin/bash
# Wiki-Pick bot - lanceur pour Mac. Double-clique pour demarrer.
cd "$(dirname "$0")" || exit 1

pause_exit() { echo; read -r -n 1 -p "Appuie sur une touche pour fermer..."; echo; exit "${1:-0}"; }

# 1. Trouver Python 3.10+
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10 ou plus récent est introuvable."
  echo "Installe-le depuis python.org, puis relance ce fichier."
  open "https://www.python.org/downloads/"
  pause_exit 1
fi

# 2. Premier lancement : demander le token
if [ ! -f .env ]; then
  echo "=================================================="
  echo "  PREMIÈRE INSTALLATION"
  echo "=================================================="
  echo "Colle le token de ton bot Telegram (donné par @BotFather) puis appuie sur Entrée."
  while true; do
    read -r -p "Token : " TOKEN
    TOKEN="$(echo "$TOKEN" | tr -d '[:space:]')"
    if [[ "$TOKEN" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]]; then break; fi
    echo "Ce token ne semble pas valide (il ressemble à 7712345678:AAHk3...). Recommence."
  done
  printf 'TELEGRAM_TOKEN=%s\nTZ=Europe/Paris\n' "$TOKEN" > .env
  chmod 600 .env
  echo "Token enregistré."
fi

# 3. Installer les dépendances (une seule fois)
if [ ! -x .venv/bin/python ]; then
  echo "Installation des composants (une seule fois, environ 1 minute)..."
  "$PY" -m venv .venv || { echo "Échec de l'installation."; pause_exit 1; }
fi
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt \
  || { echo "Échec de l'installation : vérifie ta connexion Internet."; pause_exit 1; }

# 4. Lancer le bot
clear
echo "=================================================="
echo "  Wiki-Pick bot"
echo "  Laisse cette fenêtre ouverte (tu peux la réduire)."
echo "  La fermer arrête le bot."
echo "=================================================="
echo
.venv/bin/python -m wikipick_bot
echo
echo "Le bot s'est arrêté. Lis le message juste au-dessus."
pause_exit 0
