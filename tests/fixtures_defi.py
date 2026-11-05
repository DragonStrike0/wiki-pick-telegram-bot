"""Défis réels capturés sur wiki-pick.com (GET /api/defi), un par forme.

Chaque entrée porte l'index de la bonne forme, établi en regardant les pictogrammes dessinés
et non en réutilisant la table de wikipick_bot/defi.py : la fixture reste une vérité extérieure
au code qu'elle vérifie. Les formes sont tournées comme le site les sert (rotate ±24°).
"""

CASES = [
 {
  "id": "Il-cba3JInqhc_Ut",
  "consigne": "Clique sur l'éclair",
  "expected": 1,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#40bd8f\" transform=\"rotate(13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#f6c945\" transform=\"rotate(-10 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#e2852f\" transform=\"rotate(-17 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 4a17 17 0 100 32 19 19 0 010-32z\" fill=\"#40bd8f\" transform=\"rotate(-4 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l15 13h-4v17H9V18H5z\" fill=\"#e2852f\" transform=\"rotate(17 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#ef6f8d\" transform=\"rotate(-1 20 20)\"/></svg>"
  ]
 },
 {
  "id": "GemyI1jAj6QLQgRC",
  "consigne": "Clique sur le triangle",
  "expected": 3,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#4aa7e6\" transform=\"rotate(-14 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#a78bfa\" transform=\"rotate(7 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 4a17 17 0 100 32 19 19 0 010-32z\" fill=\"#f6c945\" transform=\"rotate(-4 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#40bd8f\" transform=\"rotate(-1 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#e2852f\" transform=\"rotate(0 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l15 13h-4v17H9V18H5z\" fill=\"#a78bfa\" transform=\"rotate(7 20 20)\"/></svg>"
  ]
 },
 {
  "id": "MXr2OOkHfuZStX2w",
  "consigne": "Clique sur la clé",
  "expected": 3,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#e2852f\" transform=\"rotate(-4 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#ef6f8d\" transform=\"rotate(13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#e2852f\" transform=\"rotate(3 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 5a9 9 0 00-8 12L5 31v5h6v-4h4v-4h4l2-2a9 9 0 006-21z\" fill=\"#4aa7e6\" transform=\"rotate(-18 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#a78bfa\" transform=\"rotate(-9 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#40bd8f\" transform=\"rotate(-21 20 20)\"/></svg>"
  ]
 },
 {
  "id": "nI3MKjr9i6FfYSfw",
  "consigne": "Clique sur la croix",
  "expected": 4,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#f6c945\" transform=\"rotate(19 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#e2852f\" transform=\"rotate(13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 5a9 9 0 00-8 12L5 31v5h6v-4h4v-4h4l2-2a9 9 0 006-21z\" fill=\"#f6c945\" transform=\"rotate(-6 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#40bd8f\" transform=\"rotate(-18 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#ef6f8d\" transform=\"rotate(20 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#e2852f\" transform=\"rotate(-19 20 20)\"/></svg>"
  ]
 },
 {
  "id": "4IxQslsgqtG96JCT",
  "consigne": "Clique sur l'étoile",
  "expected": 1,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#e2852f\" transform=\"rotate(19 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#a78bfa\" transform=\"rotate(-10 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#4aa7e6\" transform=\"rotate(-17 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#e2852f\" transform=\"rotate(1 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#40bd8f\" transform=\"rotate(19 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#f6c945\" transform=\"rotate(16 20 20)\"/></svg>"
  ]
 },
 {
  "id": "wJ7odLx-HssrPpQM",
  "consigne": "Clique sur le cœur",
  "expected": 3,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#40bd8f\" transform=\"rotate(24 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#ef6f8d\" transform=\"rotate(8 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 5a9 9 0 00-8 12L5 31v5h6v-4h4v-4h4l2-2a9 9 0 006-21z\" fill=\"#a78bfa\" transform=\"rotate(-8 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#e2852f\" transform=\"rotate(15 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#ef6f8d\" transform=\"rotate(-12 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#f6c945\" transform=\"rotate(-12 20 20)\"/></svg>"
  ]
 },
 {
  "id": "_0rsJRbUQIOQKUWw",
  "consigne": "Clique sur la lune",
  "expected": 0,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 4a17 17 0 100 32 19 19 0 010-32z\" fill=\"#a78bfa\" transform=\"rotate(19 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#4aa7e6\" transform=\"rotate(-16 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#e2852f\" transform=\"rotate(-13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l15 13h-4v17H9V18H5z\" fill=\"#40bd8f\" transform=\"rotate(17 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#4aa7e6\" transform=\"rotate(15 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#4aa7e6\" transform=\"rotate(-6 20 20)\"/></svg>"
  ]
 },
 {
  "id": "T2gzC6SQp-4HIgkC",
  "consigne": "Clique sur le carré",
  "expected": 1,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#e2852f\" transform=\"rotate(-15 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#f6c945\" transform=\"rotate(19 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#f6c945\" transform=\"rotate(20 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#a78bfa\" transform=\"rotate(-20 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#4aa7e6\" transform=\"rotate(23 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#f6c945\" transform=\"rotate(4 20 20)\"/></svg>"
  ]
 },
 {
  "id": "H56uzcmYT_wWU08G",
  "consigne": "Clique sur la maison",
  "expected": 3,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#40bd8f\" transform=\"rotate(-24 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M7 7h26v26H7z\" fill=\"#ef6f8d\" transform=\"rotate(23 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#4aa7e6\" transform=\"rotate(-13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l15 13h-4v17H9V18H5z\" fill=\"#e2852f\" transform=\"rotate(13 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M23 3L9 22h8l-4 15 16-20h-9l3-14z\" fill=\"#f6c945\" transform=\"rotate(-14 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#ef6f8d\" transform=\"rotate(11 20 20)\"/></svg>"
  ]
 },
 {
  "id": "j3EzlCYNI1FUZ11K",
  "consigne": "Clique sur la goutte",
  "expected": 5,
  "choix": [
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M27 4a17 17 0 100 32 19 19 0 010-32z\" fill=\"#a78bfa\" transform=\"rotate(24 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 35C6 26 3 19 7 13c3-5 10-4 13 2 3-6 10-7 13-2 4 6 1 13-13 22z\" fill=\"#e2852f\" transform=\"rotate(-1 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M16 4h8v12h12v8H24v12h-8V24H4v-8h12z\" fill=\"#40bd8f\" transform=\"rotate(-17 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 5l16 29H4z\" fill=\"#e2852f\" transform=\"rotate(-7 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z\" fill=\"#e2852f\" transform=\"rotate(-11 20 20)\"/></svg>",
   "<svg viewBox=\"0 0 40 40\" aria-hidden=\"true\"><path d=\"M20 3c8 10 12 15 12 20a12 12 0 01-24 0c0-5 4-10 12-20z\" fill=\"#4aa7e6\" transform=\"rotate(17 20 20)\"/></svg>"
  ]
 }
]
