# 🤖 Wiki-Pick bot

Un assistant personnel pour **ton** compte [Wiki-Pick](https://wiki-pick.com), piloté depuis Telegram :

- 📦 **ouvre tes paquets** dès qu'ils arrivent ;
- 🔔 **t'annonce les belles cartes** (mythiques, légendaires, exceptionnelles, chromatiques… c'est toi qui choisis) ;
- 🎲 **relance gratuitement** une carte quand un paquet ne contient que des communes ;
- 🏆 **récupère tes récompenses** : série de connexion, quêtes, **Season Pass** et **défis WBC** ;
- 🔁 t'alerte quand on te **propose un échange**, avec des boutons Accepter / Refuser ;
- 🚨 te prévient quand tu es **surenchéri**, quand une **carte de ta liste de souhaits** ou une **rareté** est mise en vente ;
- 💰 te laisse **consulter le marché, miser et vendre** depuis ton téléphone ;
- 🌙 t'envoie un **résumé chaque soir**, et le **graphique de ta semaine** le dimanche ;
- 🧩 t'envoie la vérification « Es-tu un robot ? » **dans Telegram** : tu touches la bonne forme, il ouvre le paquet — ou la résout seul si tu actives `defi_auto` ;
- 🃏 liste tes **doublons** et t'aide à les vendre avec un **prix conseillé** ;
- 😴 respecte tes **heures silencieuses** : la nuit, il garde ses messages pour ton réveil ;
- ⚙️ **tout se règle dans Telegram** avec `/reglages` : des boutons, une explication pour chaque réglage, rien à retoucher sur le serveur.

Chaque personne installe **sa propre copie**, avec **son propre bot Telegram**. Tu ne confies ton compte à personne.

---

## Sommaire

1. [À lire avant de commencer](#1-à-lire-avant-de-commencer)
2. [Créer ton bot Telegram](#2-créer-ton-bot-telegram)
3. [Installer le bot](#3-installer-le-bot), au choix sur Proxmox, un serveur Linux ou ton PC Windows
4. [Premier démarrage : relier Telegram et Wiki-Pick](#4-premier-démarrage)
5. [Les réglages expliqués](#5-les-réglages-expliqués)
6. [Toutes les commandes](#6-toutes-les-commandes)
7. [Au quotidien](#7-au-quotidien)
8. [Dépannage](#8-dépannage)
9. [Partager le bot à un ami](#9-partager-le-bot-à-un-ami)
10. [Plusieurs comptes sur le même serveur](#10-plusieurs-comptes-sur-le-même-serveur)

---

## 1. À lire avant de commencer

- **La vérification « Es-tu un robot ? »** : environ toutes les 3 heures, Wiki-Pick demande de prouver qu'un humain est là avant d'ouvrir un paquet. Par défaut le bot se met en pause, te prévient sur Telegram et reprend dès que tu as ouvert **un** paquet toi-même sur le site. Le réglage **Résolution automatique du défi** (`defi_auto`, désactivé par défaut) change cela : le bot lit la consigne, compare les six formes à son vocabulaire et répond seul quand il est sûr à 90 %. Le site demande cette vérification précisément pour s'assurer qu'un humain est présent ; l'activer revient à t'en dispenser, et une telle automatisation est plus susceptible d'être contraire à ses conditions d'utilisation. Voir [§5](#5-les-réglages-expliqués).
- **Règles du site** : un bot n'est pas forcément autorisé par les conditions d'utilisation de Wiki-Pick. Lis-les. Tu utilises ce bot sous ta propre responsabilité, et un compte peut être sanctionné.
- **API non officielle** : le bot utilise les mêmes requêtes que le site lui-même. Si Wiki-Pick change son fonctionnement, certaines fonctions peuvent cesser de marcher jusqu'à une mise à jour du bot.
- **Ce que le bot ne fait jamais** : recycler ou supprimer une carte, acheter quoi que ce soit avec de l'argent réel, miser ou vendre sans ta confirmation.

**Il te faut :**
- un compte Wiki-Pick et un compte Telegram ;
- une machine allumée en permanence pour que le bot tourne 24 h/24 (serveur Proxmox, VPS, Raspberry Pi…). Un PC fonctionne aussi, mais le bot s'arrête quand le PC s'éteint ;
- un ordinateur (pas un téléphone) **une seule fois**, pour copier ton cookie Wiki-Pick.

---

## 2. Créer ton bot Telegram

1. Dans Telegram, cherche **@BotFather** (avec la coche bleue) et ouvre la conversation.
2. Envoie `/newbot`.
3. Donne un nom à ton bot (par exemple `Mon Wiki-Pick`), puis un identifiant qui finit par `bot` (par exemple `alice_wikipick_bot`).
4. BotFather te répond avec un **token** de la forme `123456789:AAH...`. **Garde-le secret** : avec, n'importe qui peut contrôler ton bot.

---

## 3. Installer le bot

Choisis **une** des trois méthodes.

### Méthode A : Proxmox (conteneur LXC + Docker), recommandée pour un homelab

**A1. Télécharger le modèle Debian**

Interface Proxmox (`https://IP_PROXMOX:8006`) → ton stockage **local** → **CT Templates** → **Templates** → `debian-12-standard` → **Download**.

**A2. Créer le conteneur** (bouton **Create CT**)

| Onglet | Valeur |
|---|---|
| General | nom `wikipick-bot`, un mot de passe root, laisse **Unprivileged container** coché |
| Template | debian-12-standard |
| Disks | 4 Go |
| CPU | 1 cœur |
| Memory | 512 Mo |
| Network | IPv4 en **DHCP** |

**A3. Options indispensables pour Docker**

Sélectionne le conteneur → **Options** :
- **Features** → coche **Nesting** et **keyctl** ;
- **Start at boot** → **Yes**.

Puis clique **Start** (ou **Reboot** s'il tourne déjà).

**A4. Installer Docker**

Ouvre **Console**, connecte-toi en `root`, puis :
```bash
apt update && apt upgrade -y
apt install -y curl unzip
curl -fsSL https://get.docker.com | sh
docker compose version        # doit afficher un numéro de version
ip -4 a show eth0             # note l'adresse IP (ex : 192.168.1.50)
```

**A5. Autoriser la copie de fichiers depuis ton PC**

```bash
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
systemctl restart ssh
```

**A6. Envoyer le bot sur le conteneur**

Sur ton PC, ouvre un terminal (PowerShell sous Windows) dans le dossier qui contient `wikipick-bot.zip` :
```bash
scp wikipick-bot.zip root@192.168.1.50:/root/
```
Tu peux aussi utiliser WinSCP ou FileZilla en SFTP.

**A7. Configurer et lancer** (dans la console du conteneur)

```bash
cd /root
unzip wikipick-bot.zip
cd wikipick-bot
cp .env.example .env
nano .env
```
Colle ton token Telegram après `TELEGRAM_TOKEN=`, puis enregistre avec `Ctrl+O`, Entrée et `Ctrl+X`. Ensuite :
```bash
chmod 600 .env
docker compose up -d --build
docker compose logs -f
```
La première construction prend une à deux minutes. Passe ensuite à l'[étape 4](#4-premier-démarrage). `Ctrl+C` quitte l'affichage des logs, le bot continue de tourner.

### Méthode B : serveur Linux, VPS ou Raspberry Pi avec Docker

```bash
curl -fsSL https://get.docker.com | sh       # si Docker n'est pas installé
unzip wikipick-bot.zip && cd wikipick-bot
cp .env.example .env && nano .env            # colle ton TELEGRAM_TOKEN
chmod 600 .env
docker compose up -d --build
docker compose logs -f
```

### Méthode C : PC Windows ou Mac, sans Docker (le plus simple)

1. Installe **Python 3.10 ou plus récent** depuis python.org. Sur Windows, **coche « Add python.exe to PATH »**.
2. Dézippe `wikipick-bot.zip` dans un dossier où il restera (par exemple `Documents`).
3. Double-clique sur **`demarrer-windows.bat`**. Sur Mac, fais clic droit sur **`demarrer-mac.command`** → **Ouvrir**.
4. Colle ton token Telegram quand il est demandé. Le script installe tout et lance le bot.

Laisse la fenêtre ouverte (réduite) : la fermer arrête le bot. Sur Windows, **`demarrage-auto-windows.bat`** active ou désactive le lancement automatique à l'ouverture de session. Le bot ne tourne que quand le PC est allumé et pas en veille.

---

## 4. Premier démarrage

### 4a. Relier le bot à ton Telegram

Dans les logs (`docker compose logs`, ou la fenêtre du terminal), tu vois :
```
============================================================
  CODE D'APPAIRAGE : 482913
  Sur Telegram, envoie à ton bot :  /start 482913
============================================================
```
Ouvre ton bot dans Telegram et envoie exactement `/start 482913`, avec ton code à toi. Le bot répond « C'est relié ! ». À partir de là, **il n'écoute plus que toi**. Il ignore tous les autres comptes Telegram.

> Après 5 mauvais codes, un nouveau code est généré : regarde à nouveau les logs.

### 4b. Relier ton compte Wiki-Pick (le cookie)

Le bot se connecte à Wiki-Pick avec le **cookie de session** de ton navigateur. Ton mot de passe n'est jamais demandé.

Donne au bot **une session à lui**, ouverte dans une fenêtre privée : si tu te déconnectes plus tard dans ton navigateur habituel, le bot n'est pas touché.

Sur **ordinateur** :
1. Ouvre une **fenêtre de navigation privée** (`Ctrl+Maj+N` sur Chrome/Edge, `Ctrl+Maj+P` sur Firefox) et connecte-toi sur wiki-pick.com.
2. Appuie sur **F12** → onglet **Réseau** (ou *Network*).
3. Recharge la page (**F5**), puis clique sur la ligne **`state`** dans la liste.
4. Dans **En-têtes de requête** (*Request Headers*), trouve **`Cookie`** et copie **toute** la valeur. Elle ressemble à `ww_app=...; ww_s=...`.
5. Envoie au bot : `/cookie ww_app=...; ww_s=...`
6. **Ferme la fenêtre privée avec la croix, sans cliquer sur « Se déconnecter »** : une déconnexion supprimerait la session du bot.

Le bot **efface ton message** aussitôt, vérifie le cookie et répond « ✅ Compte relié : TonPseudo ». C'est terminé : il commence à travailler. Quand le site renouvelle la session, le bot suit tout seul.

> Plusieurs comptes sur le même PC ? Utilise un profil de navigateur par compte (Chrome/Edge : icône de profil → Ajouter) plutôt que de te déconnecter et reconnecter.

> ⚠️ Ce cookie donne accès à ton compte. Ne le colle nulle part ailleurs que dans ton propre bot.

### 4c. Vérifier

- `/statut` : doit afficher ton pseudo et ton nombre de paquets.
- `/reglages` : pour tout ajuster (voir ci-dessous).

---

## 5. Les réglages expliqués

Envoie `/reglages`, choisis une rubrique (📦 Paquets, 🔔 Annonces, 🏆 Récompenses, 💰 Marché, 🚨 Alertes), puis touche un réglage : le bot affiche à quoi il sert, sa valeur actuelle et des boutons pour le changer. Un point **•** marque les réglages que tu as personnalisés, et **↩️ Valeur par défaut** annule ta modification. Tout est enregistré et survit aux redémarrages.

Pour une valeur précise qui n'est pas proposée en bouton : `/set nom valeur`, par exemple `/set max_bid 750`.

### 📦 Paquets

| Réglage | Nom pour `/set` | Défaut | À quoi ça sert |
|---|---|---|---|
| Ouverture automatique | `auto_open` | oui | Le bot ouvre tes paquets dès qu'ils arrivent. Sur « non », il n'ouvre plus rien seul (tu utilises `/ouvrir`). `/pause` et `/reprise` changent ce réglage. |
| Paquets gardés en réserve | `min_reserve` | 0 | Nombre de paquets que le bot ne touche jamais, pour que tu en gardes à ouvrir toi-même. Pratique pour passer la vérification humaine sans attendre un nouveau paquet. |
| Paquets max par vérification | `max_per_cycle` | 5 | Combien de paquets au plus il ouvre d'un coup. Si tu en as 200 en stock, il les ouvre petit à petit. |
| Fréquence de vérification | `poll_seconds` | 60 s | Toutes les combien de secondes il regarde si un paquet est arrivé (30 à 3600). Un paquet arrive toutes les 10 min, 60 s suffit. |
| Pause entre deux paquets | `pack_delay` | 3 s | Attente entre deux ouvertures à la suite, pour ne pas enchaîner trop vite. |
| Vérification dans Telegram | `defi_telegram` | oui | Quand le site demande « Es-tu un robot ? », le bot t'envoie la consigne et les formes en image, avec un bouton par forme. Tu touches la bonne : il transmet **ta** réponse et ouvre le paquet. Il faut au moins un paquet en réserve. |
| Résolution automatique du défi | `defi_auto` | non | Le bot répond lui-même à la vérification : il lit la consigne, compare les six formes aux dix silhouettes qu'utilise le site et transmet la réponse quand le recouvrement dépasse 90 % et devance nettement les autres. En cas de doute il s'abstient et retombe sur la ligne du dessus. Une seule tentative par vérification : si le site refuse, le bot ne réessaie pas seul. |
| Relance gratuite automatique | `auto_relance` | oui | Quand un paquet ne contient que des communes, le site offre de relancer une carte : le bot le fait, en relançant de préférence un doublon. |

### 🔔 Annonces

| Réglage | Nom pour `/set` | Défaut | À quoi ça sert |
|---|---|---|---|
| Raretés annoncées | `notify_rarities` | M, L, UR | Un message pour chaque carte de ces raretés. Touche une rareté pour l'ajouter ou la retirer. |
| Annoncer les chromatiques | `notify_shiny` | oui | Un message pour chaque chromatique, quelle que soit sa rareté. |
| Résumé de chaque paquet | `pack_summary` | non | Un message par paquet avec toutes ses cartes, même sans belle prise. Ça fait beaucoup de messages. |
| Publier dans le fil du site | `share_feed` | oui | Tes belles prises apparaissent dans le fil de tes amis sur Wiki-Pick, comme quand tu retournes les cartes toi-même. « Non » = discrétion totale. |
| Rappel de vérification | `defi_reminder_h` | 3 h | Si tu n'as pas fait la vérification « Es-tu un robot ? », le bot te le rappelle toutes les X heures. 0 = un seul message. |
| Résumé du soir | `summary_enabled` | oui | Un message chaque soir : paquets, plus belles cartes, relances, récompenses, Season Pass, défis, échanges, ventes. `/resume` l'affiche à tout moment. |
| Heure du résumé | `summary_hour` | 21 h | L'heure d'envoi du résumé (fuseau `TZ` du `.env`, Paris par défaut). |
| Graphique du dimanche | `weekly_chart` | oui | Le dimanche, avec le résumé, une image de ta semaine : paquets et cartes par jour et par rareté. `/graphique` à tout moment. |
| Heures silencieuses | `quiet_enabled` | oui | La nuit, le bot garde ses messages et te les envoie regroupés au réveil. Les réponses à tes commandes arrivent toujours tout de suite. |
| Début du silence | `quiet_start` | 23 h | |
| Fin du silence | `quiet_end` | 8 h | |
| Urgences pendant le silence | `quiet_urgent` | oui | Laisse passer une surenchère ou une carte souhaitée sur une enchère qui se termine dans moins d'une heure. |

### 🏆 Récompenses

| Réglage | Nom pour `/set` | Défaut | À quoi ça sert |
|---|---|---|---|
| Récompenses automatiques | `auto_rewards` | oui | Récupère seul la série de connexion, les quêtes de bienvenue et les quêtes du jour. |
| Fréquence des récompenses | `rewards_interval_h` | 6 h | Toutes les combien d'heures il essaie (1 à 24). Les quêtes changent à minuit et se finissent au fil de la journée. |
| Annoncer les récompenses | `rewards_notify` | oui | Un message quand une récompense est récupérée. |
| Season Pass automatique | `auto_saison` | oui | Récupère chaque niveau atteint (seulement ceux auxquels ton compte a droit : les niveaux WIKI-PRO sont ignorés si tu n'es pas abonné). Les belles cartes des paquets gagnés sont annoncées. |
| Défis WBC automatiques | `auto_wbc` | oui | Dès qu'un défi est réussi, le bot réclame la carte exclusive. `/wbc` montre ta progression dans chaque défi. |

### 💰 Marché

| Réglage | Nom pour `/set` | Défaut | À quoi ça sert |
|---|---|---|---|
| Plafond de mise | `max_bid` | 0 | Mise maximale acceptée, en Wikiki. **0 = mises bloquées**, c'est la sécurité par défaut. Même avec un plafond, chaque mise demande ta confirmation. |
| Raretés du marché | `market_rarities` | M, L, UR | Ce que `/marche` affiche par défaut. |
| Durée de vente par défaut | `sale_duration` | 30m | Durée d'une enchère lancée avec `/vendre` sans durée précisée. |

### 🚨 Alertes

| Réglage | Nom pour `/set` | Défaut | À quoi ça sert |
|---|---|---|---|
| Alerte d'échange | `trade_alerts` | oui | Quand on te propose un échange : ce que tu donnes, ce que tu reçois, avec **Accepter** (confirmation demandée) et **Refuser**. Le bot signale aussi quand tes propositions sont acceptées ou refusées, et avertit si c'est toi qui paies des Wikiki ou si tu ne reçois rien. |
| Notifications du site relayées | `site_notifs` | surenchère, enchère gagnée, carte vendue, carte souhaitée en vente | Les notifications de Wiki-Pick transmises sur Telegram. Une surenchère arrive avec un bouton pour voir l'enchère et remiser. |
| Alerte marché : raretés | `market_alert_rarities` | Mythique | Prévient quand une carte de ces raretés est mise aux enchères. Aucune cochée = désactivé. |
| Alerte marché : prix max | `market_alert_max` | 0 | N'alerte que sous ce prix. 0 = quel que soit le prix. |
| Alerte cartes souhaitées | `market_wishlist` | oui | Prévient quand une carte de ta liste de souhaits (l'étoile sur le site) est aux enchères, avec un bouton pour miser. |
| Fréquence de surveillance du marché | `market_scan_min` | 5 min | Toutes les combien de minutes le bot parcourt le marché (en priorité les enchères qui se terminent bientôt). |

**Codes de rareté** : `M` mythique · `L` légendaire · `UR` exceptionnelle · `SR` épique · `R` rare · `PC` inhabituelle · `C` commune. Le site affiche aussi `EX`, `EP` et `I`, que le bot comprend.

**Cartes sonores** (depuis novembre 2026) : `SO` **Culte** 📺 (une vidéo ; « Culte ultra rare » 📺✨ en chromatique) et `MU` **Musicale** ♪ (un extrait audio). Ce ne sont pas des raretés : la carte garde la sienne (souvent commune). Le bot les reconnaît, les annonce à part, **ne les relance jamais**, et les repère au marché lui-même (`/marche culte`, `/marche musicale`), le site ne sachant pas les filtrer.

---

## 6. Toutes les commandes

Les principales apparaissent dans le menu **/** de Telegram.

| Commande | Exemple | Effet |
|---|---|---|
| `/statut` | | État du bot, ton compte, tes paquets |
| `/reglages` | | Menu des réglages avec boutons |
| `/set` | `/set min_reserve 3` | Changer un réglage à une valeur précise |
| `/cookie` | `/cookie ww_app=…; ww_s=…` | Relier ou re-relier ton compte Wiki-Pick |
| `/ouvrir` | `/ouvrir 5` | Ouvrir des paquets tout de suite (20 max) |
| `/pause`, `/reprise` | | Couper ou relancer l'ouverture automatique |
| `/stats` | | Paquets ouverts et répartition des raretés |
| `/marche` | `/marche`, `/marche L M` | Enchères en direct, avec boutons « Miser » |
| `/mesencheres` | | Enchères où tu as misé (👑 = tu mènes) |
| `/mesventes` | | Tes cartes en vente |
| `/miser` | `/miser 1234 500` | Miser sur l'enchère n° 1234 (confirmation demandée) |
| `/vendre` | `/vendre 5678 300 1h` | Vendre la carte n° 5678, départ 300 Wikiki (confirmation demandée) |
| `/echanges` | | Échanges en attente, avec boutons Accepter / Refuser / Annuler |
| `/recompenses` | | Série de connexion et quêtes : tout récupérer maintenant |
| `/saison` | `/saison`, `/saison 4` | Season Pass : récupérer tous les niveaux atteints, ou un niveau précis |
| `/wbc` | | Défis WBC : réclame les cartes gagnées, sinon montre ta progression |
| `/resume` | | Le résumé depuis le dernier résumé du soir |
| `/quetes` | | Où tu en es dans tes quêtes (aussi affiché par `/statut`) |
| `/graphique` | | L'image de ta semaine |
| `/doublons` | | Tes cartes en double ; « Vendre » propose 3 prix, toucher un prix lance l'enchère. Le bot garde toujours un exemplaire et ne touche ni aux cartes verrouillées ni à celles déjà en vente |
| `/defi` | | Recevoir la vérification « Es-tu un robot ? » dans Telegram |
| `/objectif` | `/objectif 2` | Réclamer un palier de l'objectif commun |
| `/debug` | `/debug /api/state` | Données brutes du site, pour le dépannage |
| `/aide` | | Aide |

**Où trouver les numéros ?** Le numéro d'une **enchère** est le `#1234` affiché par `/marche`. Le numéro d'une **carte** est le `(id 5678)` affiché dans les annonces du bot.

---

## 7. Au quotidien

**Quand le bot envoie 🧩 « Es-tu un robot ? »** : regarde l'image et touche le numéro de la forme demandée. Le bot transmet ta réponse et reprend. Raté ? Il t'en envoie un autre. Tu peux aussi toujours répondre sur le site. Garder un ou deux paquets en réserve (`min_reserve`) t'évite d'attendre un nouveau paquet pour le faire.

**Avec `defi_auto` activé**, ce message ne devrait plus arriver : le bot résout la vérification seul et t'annonce le paquet ouvert (ou, en cas de doute, laisse la main et t'envoie l'image comme ci-dessus). Le journal `docker compose logs` montre la ligne `Défi : Clique sur la clé · 6 formes -> cle reconnu (0.99, écart 0.51)` : le score de reconnaissance et l'écart avec le deuxième candidat sont le meilleur moyen de vérifier qu'il ne devine pas. Un refus du site est journalisé en clair et n'entraîne aucune nouvelle tentative.

**Quand le bot écrit 🔒 « Session expirée »** : refais l'[étape 4b](#4b-relier-ton-compte-wiki-pick-le-cookie) et renvoie `/cookie …`. Pas besoin de redémarrer.

**Commandes serveur utiles** (dans le dossier `wikipick-bot`) :

| Action | Commande |
|---|---|
| Voir les logs | `docker compose logs -f` (`Ctrl+C` pour sortir) |
| Arrêter | `docker compose down` |
| Démarrer | `docker compose up -d` |
| État | `docker compose ps` |
| Prise en compte d'une modification du `.env` | `docker compose up -d` (un simple `restart` ne relit pas le `.env`) |

**Mettre à jour le bot** quand une nouvelle version arrive :
```bash
cd /root/wikipick-bot
unzip -o ../wikipick-bot.zip -d ..   # écrase le code, garde ton .env et ton dossier data
docker compose up -d --build
```
Si tu avais activé le correctif MTU (voir dépannage), vérifie qu'il est toujours décommenté dans `docker-compose.yml`.

**Sauvegarde** : tout ce qui compte est dans `.env` et dans le dossier `data/` (réglages, cookie, statistiques). Sur Proxmox, une sauvegarde planifiée du conteneur (*Datacenter → Backup*) suffit.

---

## 8. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `docker compose ps` affiche `Restarting` | Le `.env` est absent ou le token est faux | `docker compose logs --tail 20` affiche la raison. Vérifie que le fichier s'appelle bien `.env` et que le token est complet. |
| Le bot ne répond pas, et les logs montrent `Boucle Telegram : ReadTimeout` ou `ConnectTimeout` | Le conteneur n'arrive pas à joindre Telegram. C'est souvent un problème de MTU sous Proxmox. | Teste d'abord `curl -s https://api.telegram.org`. Si ça répond, décommente le bloc `networks` à la fin de `docker-compose.yml`, puis `docker compose down && docker compose up -d`. Si ça ne répond pas, dans Proxmox va dans **conteneur → DNS**, mets `1.1.1.1`, puis Reboot. |
| Logs : `Unauthorized` | Le token Telegram est faux | Recopie-le depuis @BotFather, puis `docker compose up -d` |
| Logs : `Conflict` | Le même bot tourne deux fois, par exemple sur ton PC et sur le serveur | Arrête l'une des deux copies |
| Le bot répond « n'est pas encore relié » | L'appairage n'est pas fait | Récupère le code dans les logs et envoie `/start CODE` |
| « Ce cookie ne marche pas » | Le cookie est incomplet | Recopie **toute** la valeur, `ww_app` **et** `ww_s` |
| `/marche` affiche des « ? » | Le site a changé ses noms de champs | Envoie la sortie de `/debug /api/auctions?scope=live` à la personne qui t'a donné le bot |
| Les heures des logs sont décalées | Fuseau horaire | `TZ=Europe/Paris` dans `.env`, puis `docker compose up -d --build` |
| Le bot ne fait rien alors que tout est vert | Ouverture coupée ou vérification humaine en attente | `/statut` indique pourquoi |

**Repartir de zéro** (nouvel appairage, oubli du cookie et des réglages) : `docker compose down`, supprime le dossier `data`, puis `docker compose up -d`.

---

## 9. Partager le bot à un ami

- Donne-lui **le fichier `wikipick-bot.zip` d'origine**, **jamais ton dossier installé** : il contient ton `.env` (token) et `data/secrets.json` (ton cookie).
- Il crée **son propre bot** avec @BotFather et suit ce guide depuis le début.
- Chacun garde ainsi le contrôle de son compte, et personne ne voit le cookie des autres.

---

## 10. Plusieurs comptes sur le même serveur

Pour faire tourner **un bot par personne** (par exemple toi, ta sœur et ton frère) sur un seul serveur Docker. Chacun a **son propre bot Telegram** et relie **lui-même** son compte : personne ne voit le cookie des autres dans Telegram. En revanche, le serveur stocke les cookies de tout le monde : seul son administrateur doit y avoir accès.

Le script `comptes.sh` s'occupe de tout. Chaque compte a son dossier `comptes/<nom>/` avec son `.env` (le token de son bot) et son dossier `data/` (réglages, cookie, stats). Une seule image Docker est partagée.

**1. Transformer une installation existante** (ton bot actuel devient le compte `moi`, réglages et cookie conservés) :
```bash
cd /root/wikipick-bot
./comptes.sh migrer moi
```

**2. Ajouter les autres comptes.** Chacun crée d'abord **son** bot avec @BotFather (c'est obligatoire : deux comptes ne peuvent pas partager un bot) et te donne le token :
```bash
./comptes.sh ajouter soeur     # demande le token, démarre le bot, affiche le code d'appairage
./comptes.sh ajouter frere
```
Le script affiche `/start 123456` : la personne l'envoie à **son** bot depuis **son** Telegram, puis fait `/cookie …` elle-même (étape 4b).

**Au quotidien :**

| Action | Commande |
|---|---|
| Liste des comptes et état | `./comptes.sh liste` |
| Retrouver un code d'appairage | `./comptes.sh code soeur` |
| Journal d'un compte | `./comptes.sh logs soeur` |
| Mettre à jour tous les bots après une nouvelle version | `./comptes.sh maj` |
| Arrêter et retirer un compte | `./comptes.sh supprimer soeur` (le dossier est rangé dans `comptes-supprimes/`) |

En mode plusieurs comptes, le `.env` à la racine ne contient plus que `COMPOSE_FILE=docker-compose.comptes.yml` : les commandes `docker compose ps`, `logs`, `down` habituelles agissent sur tous les bots.

**Correctif MTU** (si les bots n'arrivent pas à joindre Telegram) : `echo 1400 > comptes/MTU` puis `./comptes.sh maj`.

**Ressources** : chaque bot utilise environ 50 Mo de mémoire ; un conteneur LXC de 512 Mo suffit pour 3 bots.

**Échanges entre vos comptes** : faites-les à la main, comme n'importe quel échange. Wiki-Pick peut repérer des comptes reliés (même connexion Internet) ; des échanges déséquilibrés et répétés entre eux pourraient être vus comme du transfert entre comptes multiples.
