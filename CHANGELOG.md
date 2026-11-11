# Historique des versions

## v3.3 — 9 novembre 2026

Prise en compte des cartes sonores ajoutées au jeu les 7 et 8 novembre.

- **Culte** (📺, une vidéo ; « Culte ultra rare » en chromatique) et **Musicale** (♪, un extrait audio) reconnues partout : annonces dédiées, résumé, `/stats`, graphique, `/doublons`, échanges, marché.
- **Relance gratuite** : ne relance jamais une carte Culte ou Musicale, même de rareté commune.
- **Réglages** : « Culte » et « Musicale » ajoutées aux raretés annoncées (cochées par défaut, et ajoutées une fois aux listes déjà personnalisées) et aux alertes de marché.
- **Marché** : le site ne filtre pas ces cartes ; le bot les repère lui-même (`/marche culte`, `/marche musicale`, alertes).
- Prix conseillé : pas de médiane de rareté pour une carte sonore (elle ne dit rien de sa valeur).

- **Résolution automatique du défi « Es-tu un robot ? »** (`defi_auto`, désactivé par défaut) : le bot lit la consigne en français, rend les six pictogrammes SVG, annule la rotation du site et compare chaque silhouette aux dix formes de son vocabulaire. Il répond seul si le recouvrement dépasse 90 % et devance le deuxième candidat de 0.15. En cas de doute il s'abstient et la vérification part dans Telegram comme avant.
- Mesuré sur 60 défis réels : 60/60 de bonnes réponses, marge minimale 0.21, 97 ms de calcul une fois les modèles en cache. Une forme absente du vocabulaire du site plafonne à 0.86 de recouvrement, d'où le seuil de 0.90.
- Une seule tentative par vérification : un refus du site n'est jamais rejoué automatiquement, et l'échec est journalisé avec le score obtenu.
- Le défi déjà téléchargé est réutilisé pour l'affichage manuel : plus de second appel `/api/defi` dans le même cycle.
- `/statut` et `/defi` indiquent le mode en vigueur.

## v3.2.1 — 5 novembre 2026

- Vérification dans Telegram : quand le site la demande alors qu'il n'y a aucun paquet en réserve, le bot attend le prochain paquet et envoie alors les formes en image (avant : message « ouvre-le toi-même » et plus d'image ensuite).

## v3.2 — 5 novembre 2026

- **Vérification « Es-tu un robot ? » dans Telegram** : la consigne et les formes en image, un bouton par forme ; le bot transmet la réponse de l'utilisateur et ouvre le paquet (`/defi`).
- **Heures silencieuses** (23 h → 8 h par défaut) : messages gardés et envoyés groupés au réveil, urgences qui passent quand même, réponses aux commandes jamais retenues.
- **Quêtes** : progression affichée dans `/statut` et `/quetes`.
- **`/doublons`** : cartes en double triées par rareté, bouton « Vendre » avec 3 prix conseillés (historique WIKI-PRO, sinon même carte en vente, sinon médiane de la rareté).
- **Graphique de la semaine** : image le dimanche avec le résumé, `/graphique` à tout moment.
- Nouvelles dépendances : Pillow et resvg-py (installées automatiquement par les lanceurs et Docker).

## v3.1 — 3 novembre 2026

- Le cookie renouvelé par Wiki-Pick est suivi et enregistré automatiquement : la session ne « vieillit » plus.
- Un appel refusé par le site n'est plus pris pour une session expirée sans vérification.
- Les commandes (`/statut`…) répondent toujours, même quand la session est refusée.
- Conseil ajouté : donner au bot une session à lui (fenêtre privée, sans se déconnecter).

## v3.0 — 3 novembre 2026

- **Échanges** : alerte à la réception avec boutons Accepter (confirmation) / Refuser, suivi des propositions envoyées, `/echanges`, avertissement quand c'est toi qui paies ou que tu ne reçois rien.
- **Alertes** : notifications du site relayées (surenchère, enchère gagnée, carte vendue, carte souhaitée en vente) ; surveillance du marché par rareté, prix maximum et liste de souhaits.
- **Season Pass** et **défis WBC** réclamés automatiquement ; `/saison`, `/wbc` avec progression.
- **Relance gratuite** automatique des paquets 100 % communes.
- **Résumé du soir** à heure réglable ; `/resume`.
- Réglages rangés en 5 rubriques (27 réglages).
- `comptes.sh` : plusieurs bots sur un même serveur, un par compte.

## v2.0 — 2 novembre 2026

- Tous les réglages modifiables depuis Telegram (`/reglages`, `/set`).
- Appairage par code (`/start CODE`) et `/cookie` : seul le token Telegram est à mettre dans le `.env`.
- Lanceurs Windows et Mac en double-clic, lancement automatique avec Windows.

## v1.0 — 2 novembre 2026

- Ouverture automatique des paquets, annonces des cartes rares sur Telegram.
- Récupération des récompenses, marché (consultation, mises et ventes avec confirmation).
