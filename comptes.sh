#!/bin/bash
# =============================================================================
#  Wiki-Pick bot : plusieurs bots sur la même machine (un par compte Wiki-Pick)
#
#  Chaque compte a son dossier comptes/<nom>/ :
#    comptes/<nom>/.env   -> le token de SON bot Telegram
#    comptes/<nom>/data/  -> ses réglages, son cookie, ses stats
#  Une seule image Docker est construite et partagée par tous les bots.
#
#  ./comptes.sh migrer [nom]    transforme l'installation actuelle (1 bot) en compte <nom> (défaut : moi)
#  ./comptes.sh ajouter <nom>   ajoute un compte (demande le token) et le démarre
#  ./comptes.sh liste           liste les comptes et leur état
#  ./comptes.sh code <nom>      affiche le code d'appairage d'un compte
#  ./comptes.sh logs <nom>      journal en direct d'un compte (Ctrl+C pour quitter)
#  ./comptes.sh maj             reconstruit et redémarre tous les bots (après une mise à jour du code)
#  ./comptes.sh supprimer <nom> arrête un compte et range son dossier dans comptes-supprimes/
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")"

COMPOSE_FILE_NAME="docker-compose.comptes.yml"
NAME_RE='^[a-z0-9][a-z0-9-]{0,19}$'

die() { echo "❌ $*" >&2; exit 1; }
need_docker() { command -v docker >/dev/null 2>&1 || die "Docker n'est pas installé."; }
dc() { docker compose -f "$COMPOSE_FILE_NAME" "$@"; }

comptes() {
  local d
  for d in comptes/*/; do
    [ -f "${d}.env" ] && basename "$d"
  done 2>/dev/null || true
}

generer() {
  local noms n
  noms=$(comptes)
  {
    echo "# Généré par ./comptes.sh : ne pas modifier à la main (relance ./comptes.sh maj après un changement)."
    echo "x-bot: &bot"
    echo "  build: ."
    echo "  image: wikipick-bot:local"
    echo "  restart: unless-stopped"
    echo ""
    echo "services:"
    if [ -z "$noms" ]; then
      echo "  {}"
    fi
    for n in $noms; do
      echo "  $n:"
      echo "    <<: *bot"
      echo "    env_file: comptes/$n/.env"
      echo "    environment:"
      echo "      DATA_DIR: /app/data"
      echo "      TZ: \${TZ:-Europe/Paris}"
      echo "    volumes:"
      echo "      - ./comptes/$n/data:/app/data"
    done
    if [ -f comptes/MTU ]; then
      echo ""
      echo "networks:"
      echo "  default:"
      echo "    driver_opts:"
      echo "      com.docker.network.driver.mtu: $(tr -dc 0-9 < comptes/MTU)"
    fi
  } > "$COMPOSE_FILE_NAME"
  # .env racine : indique à « docker compose » d'utiliser ce fichier par défaut
  {
    echo "# Mode plusieurs comptes : les tokens sont dans comptes/<nom>/.env"
    echo "COMPOSE_FILE=$COMPOSE_FILE_NAME"
    echo "TZ=${TZ:-Europe/Paris}"
  } > .env
}

lire_token() {
  local token
  while true; do
    read -r -p "Token du bot Telegram (donné par @BotFather) : " token
    token="$(echo "$token" | tr -d '[:space:]' | tr -d "'\"")"
    if [[ "$token" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]]; then
      if grep -qs "TELEGRAM_TOKEN=$token" comptes/*/.env; then
        echo "Ce token est déjà utilisé par un autre compte : chaque compte doit avoir SON propre bot." >&2
        continue
      fi
      echo "$token"
      return
    fi
    echo "Token invalide (il ressemble à 7712345678:AAHk3...). Recommence." >&2
  done
}

montrer_code() {
  local n="$1" code="" i
  for i in $(seq 1 20); do
    code=$(dc logs --no-log-prefix "$n" 2>/dev/null | grep -o "CODE D'APPAIRAGE : [0-9]*" | tail -1 | grep -o '[0-9]*$' || true)
    [ -n "$code" ] && break
    sleep 2
  done
  if [ -n "$code" ]; then
    echo ""
    echo "  👉 Le titulaire du compte « $n » envoie à SON bot Telegram :   /start $code"
    echo "     puis /cookie avec son cookie Wiki-Pick (voir le README)."
    echo ""
  elif dc logs --no-log-prefix "$n" 2>/dev/null | grep -q "démarré\|données dans"; then
    echo "Aucun code d'appairage : ce bot est sans doute déjà relié à un Telegram."
  else
    echo "Pas encore de code. Regarde le journal : ./comptes.sh logs $n"
  fi
}

cmd="${1:-aide}"
case "$cmd" in
  migrer)
    need_docker
    n="${2:-moi}"
    [[ "$n" =~ $NAME_RE ]] || die "Nom invalide : minuscules, chiffres et tirets, 20 caractères max."
    grep -qs '^TELEGRAM_TOKEN=' .env || die "Pas de .env avec un TELEGRAM_TOKEN ici : rien à migrer. Utilise ./comptes.sh ajouter <nom>."
    [ -e "comptes/$n" ] && die "Le compte « $n » existe déjà."
    echo "Arrêt du bot actuel..."
    docker compose -f docker-compose.yml down || true
    mkdir -p "comptes/$n"
    mv .env "comptes/$n/.env"
    chmod 600 "comptes/$n/.env"
    if [ -d data ]; then mv data "comptes/$n/data"; else mkdir -p "comptes/$n/data"; fi
    generer
    dc up -d --build
    echo "✅ Ton bot tourne maintenant comme compte « $n » (réglages, cookie et appairage conservés)."
    echo "   Ajoute les autres : ./comptes.sh ajouter soeur   puis   ./comptes.sh ajouter frere"
    ;;
  ajouter)
    need_docker
    n="${2:-}"
    [ -n "$n" ] || die "Usage : ./comptes.sh ajouter <nom>   (ex : soeur)"
    [[ "$n" =~ $NAME_RE ]] || die "Nom invalide : minuscules, chiffres et tirets, 20 caractères max."
    [ -e "comptes/$n" ] && die "Le compte « $n » existe déjà."
    if grep -qs '^TELEGRAM_TOKEN=' .env; then
      die "Un bot est encore configuré en mode simple (.env à la racine). Lance d'abord : ./comptes.sh migrer"
    fi
    echo "Nouveau compte « $n ». Crée d'abord un bot dédié avec @BotFather sur Telegram."
    token=$(lire_token)
    mkdir -p "comptes/$n/data"
    printf 'TELEGRAM_TOKEN=%s\n' "$token" > "comptes/$n/.env"
    chmod 600 "comptes/$n/.env"
    generer
    dc up -d --build "$n"
    echo "✅ Compte « $n » démarré."
    montrer_code "$n"
    ;;
  liste)
    need_docker
    noms=$(comptes)
    [ -n "$noms" ] || { echo "Aucun compte. ./comptes.sh ajouter <nom>"; exit 0; }
    [ -f "$COMPOSE_FILE_NAME" ] || generer
    dc ps --format 'table {{.Service}}\t{{.Status}}'
    ;;
  code)
    need_docker
    [ -n "${2:-}" ] || die "Usage : ./comptes.sh code <nom>"
    montrer_code "$2"
    ;;
  logs)
    need_docker
    [ -n "${2:-}" ] || die "Usage : ./comptes.sh logs <nom>"
    dc logs -f --tail 50 "$2"
    ;;
  maj)
    need_docker
    generer
    dc up -d --build --remove-orphans
    echo "✅ Tous les bots sont à jour et redémarrés."
    ;;
  supprimer)
    need_docker
    n="${2:-}"
    [ -n "$n" ] && [ -d "comptes/$n" ] || die "Compte inconnu : ${n:-?}"
    read -r -p "Arrêter le bot « $n » et ranger son dossier dans comptes-supprimes/ ? (oui/non) " ok
    [ "$ok" = "oui" ] || { echo "Annulé."; exit 0; }
    dc stop "$n" || true
    dc rm -f "$n" || true
    mkdir -p comptes-supprimes
    mv "comptes/$n" "comptes-supprimes/$n-$(date +%Y%m%d-%H%M%S)"
    generer
    echo "✅ Compte « $n » arrêté. Son dossier est dans comptes-supprimes/ (efface-le quand tu veux)."
    ;;
  *)
    sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
    ;;
esac
