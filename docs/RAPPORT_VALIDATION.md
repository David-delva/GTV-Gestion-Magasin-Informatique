# Rapport de validation, GTV Gestion 1.0.0

Date : 19 décembre 2026. Poste de développement sous Windows 10 Pro 22H2.

Ce rapport dit ce qui a été vérifié, comment, et ce qui reste à vérifier sur le poste du magasin.
Aucun essai n'a touché aux données réelles : GTV Stock (`%APPDATA%\GTVStock`) a seulement été
copié, et l'application Electron « GTV Gestion » 2.0.2 n'a pas été lancée ni modifiée.

## 1. Tests automatiques du serveur

`backend\.venv\Scripts\python -m pytest -q` : **170 tests, tous verts.**

Une protection installée par `tests\conftest.py` remplace `socket.connect` pendant toute la suite.
Elle refuse toute adresse autre que la boucle locale, si bien qu'un test qui tenterait d'aller sur
le réseau échouerait.

| Fichier | Tests | Ce qui est couvert |
|---|---|---|
| test_auth.py | 36 | installation unique, connexion, blocage persistant après redémarrage, inactivité, durée maximale, récupération du Super Admin, mot de passe à changer |
| test_matrice_droits.py | 4 | chaque route déclare une permission (sauf la liste publique), 401 sans jeton, chaque profil reçoit 403 ou succès selon la matrice, mot de passe à changer bloque tout |
| test_separation_resilience.py | 4 | une opération Magasin laisse la base Informatique identique (et l'inverse), aucune table partagée, processus tué en pleine transaction sans écriture partielle |
| test_sauvegardes.py | 14 | archive et manifeste, empreintes, archive corrompue refusée avec retour arrière, sessions purgées, destination externe absente, rotation |
| test_import_gtvstock.py | 7 | import par l'assistant et par archive, écart refusé sans rien modifier, source endommagée, archive étrangère |
| test_demarrage.py | 6 | base absente signalée sans recréation, base endommagée, restauration de secours, page d'erreur échappée, identité distincte de l'application Electron |
| test_informatique.py | 22 | équipements, affectations atomiques, prêts, transferts, réforme, interventions, logiciels, pièces jointes, inventaire |
| test_rapports_pdf.py | 5 | les 4 rapports PDF et leur contenu |
| autres fichiers | 72 | règles Magasin reprises de GTV Stock (références, codes-barres, mouvements, images, journal, horloge, supervision) |

## 2. Interface

- `npx tsc -b --noEmit` : aucune erreur, TypeScript strict, aucun `any`.
- `npm test` : **21 tests vitest verts** (règle de mot de passe, page d'accueil selon les droits,
  formats de montant et de date, `ProtectedRoute` dans ses 4 cas, menu selon le rôle,
  déconnexion : révocation avec le jeton et retour immédiat à l'écran de connexion).
- `npm run build` : réussi.
- `npm audit` et `npm audit --omit=dev` : 0 vulnérabilité (après passage à vitest 5.1.2).
- Recherche d'adresses externes dans `frontend\dist` : seules des constantes de bibliothèques
  (espaces de noms w3.org, liens de documentation dans des messages d'erreur). Aucune ressource
  n'est chargée depuis Internet.

- Déconnexion mesurée dans Edge depuis le Magasin, l'Administration et l'Informatique : formulaire
  de connexion affiché en 62 à 64 ms, `POST /api/auth/logout` en 204.

## 3. Rendu des écrans

Edge sans interface, sur un serveur local et des données de démonstration du dossier temporaire :
23 écrans ouverts (Administration, Informatique, Magasin, À propos, Mon compte), **0 erreur
JavaScript**. Le tableau de bord général, la fiche équipement, la fiche intervention et l'écran
Sauvegardes ont été relus sur capture.

Pour le manuel PDF (`docs/MANUEL_UTILISATEUR_GTV_GESTION.pdf`), environ 95 écrans ont été capturés
de la même façon, avec un compte par rôle, puis relus un par un. Cette relecture a montré que le
compte Consultation voyait les boutons Excel et PDF du Magasin (le serveur répondait 403). Les
boutons sont désormais masqués sans la permission `magasin.exports`, et les captures ont été refaites.

## 4. Reprise des données réelles de GTV Stock

Sur une copie de `%APPDATA%\GTVStock` placée dans le dossier temporaire :

| Élément | Source | Importé |
|---|---|---|
| Catégories | 9 | 9 |
| Matériels | 1 | 1 |
| Emprunteurs | 2 | 2 |
| Mouvements | 1 | 1 |
| Comptes connectables | 1 | 1 |
| Prêts en cours | 0 | 0 |
| Valeur d'achat totale | 1 500 000 FCFA | 1 500 000 FCFA |
| Photos | 0 | 0 |

Aucun écart. Le compte administrateur de GTV Stock, resté sur son mot de passe d'origine, a été
repris puis désactivé comme prévu. L'empreinte SHA-256 de `gtv_stock.db` dans
`%APPDATA%\GTVStock` était la même avant et après les essais.

## 5. Exécutables

| Fichier | Taille | SHA-256 (début) |
|---|---|---|
| dist\GTVGestion.exe | 37,7 Mo | 3b5a636c6895d114 |
| dist\GTVGestion\ (version dossier) | 68 Mo | GTVGestion.exe : f6bcc55b76283c71 |

L'empreinte complète est dans `dist\SHA256SUMS.txt` quand `build.bat` est utilisé.

Essai de `GTVGestion.exe` sur une racine d'essai (`GTVGESTION_DATA_DIR`), piloté par l'API locale :

1. Démarrage en 6,4 s, assistant proposé (`installe: false`), GTV Stock détecté.
2. `/api/docs` répond 404 : la documentation de l'API n'est pas exposée dans l'exe.
3. Import GTV Stock : mêmes compteurs que ci-dessus, aucun écart.
4. Création du Super Admin, code de récupération reçu. « À propos » indique 1.0.0, mode exe.
5. Magasin : matériel GTV-GEN-001 (code 2000000000022), emprunteur, sortie enregistrée.
6. Informatique : équipement GTV-IT-PC-001 (code 2100000000012), affecté au service Informatique.
7. Les 4 PDF (état du stock, rapport Magasin, état du parc, rapport Informatique) sont produits
   avec le logo ; l'export Excel du matériel aussi. reportlab et Pillow sont donc bien embarqués.
8. Sauvegarde manuelle, ajout d'un matériel, restauration : sessions fermées (401), matériel ajouté
   disparu, données revenues à la sauvegarde.
9. Fermeture par la fenêtre en 4,8 s, code de sortie 0.
10. Second lancement : connexion directe, l'assistant ne revient pas. Racine créée :
    `backups, config, data, files, logs, webview`, avec les 3 bases dans `data\auth`,
    `data\magasin`, `data\informatique`.

La version dossier démarre en 3,6 s sur la même racine et se ferme proprement. Rien n'est écrit
à côté des exécutables dans `dist`.

Lors d'un premier essai, la protection du dossier par icacls a posé les bons droits
(Administrateurs, SYSTEM et l'utilisateur, en contrôle total, sans héritage). L'outil de test, qui
tourne dans un environnement isolé, a alors perdu son propre accès au journal. L'application n'est
pas en cause ; les essais suivants ont été faits avec `GTVGESTION_PROTEGER_DOSSIER=0`.

## 6. Non vérifié ici

À faire sur le poste du magasin, par une personne devant l'écran :

- Installateur : Inno Setup n'est pas installé sur ce poste, `GTVGestion-Setup-1.0.0.exe` n'a donc
  pas été produit. Après son installation (`winget install JRSoftware.InnoSetup`), vérifier
  l'installation, une mise à jour (données gardées) et la désinstallation (données gardées par
  défaut, dossier `backups` toujours conservé).
- Fonctionnement avec Wi-Fi et Ethernet coupés.
- Windows 11.
- Impression réelle d'un bon de sortie et d'étiquettes.
- Douchette réelle (Magasin et Informatique).
- Copie externe vers une vraie clé USB, puis restauration depuis cette clé sur un autre PC.
- Fenêtre de l'application : les essais ci-dessus passaient par l'API ; l'interface dans la
  fenêtre WebView2 n'a pas été parcourue à la main.
