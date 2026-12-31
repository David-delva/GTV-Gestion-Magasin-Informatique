# GTV Gestion (hors ligne)

Application de bureau Windows de Gabon Télévision pour deux services : le **Magasin** (matériel de
tournage, sorties, retours, inventaires) et l'**Informatique** (parc, affectations, maintenance,
logiciels). Un espace **Super Admin** gère les comptes, les paramètres, les journaux et les sauvegardes.

Tout fonctionne sur le poste, sans Internet : pas de serveur, pas de compte en ligne, pas de CDN.
Les données sont dans trois bases SQLite séparées (comptes, Magasin, Informatique).

GTV Gestion remplace GTV Stock 1.1.0 et reprend ses données. Il cohabite avec l'application Electron
« GTV Gestion » 2.0.2 installée sur certains postes : dossiers, raccourcis et identifiants différents,
aucune donnée partagée.

Documentation détaillée :
- [docs/MANUEL_UTILISATEUR_GTV_GESTION.pdf](docs/MANUEL_UTILISATEUR_GTV_GESTION.pdf) : manuel
  illustré de 58 pages, écran par écran et compte par compte, avec de vraies captures de
  l'application (données fictives) ;
- [docs/GUIDE_ADMIN_MAGASIN.pdf](docs/GUIDE_ADMIN_MAGASIN.pdf) : guide de l'administrateur du
  Magasin en 40 pages, étape par étape, avec de vraies captures de l'application (données
  fictives) ;
- [docs/GUIDE_INSTALLATION.md](docs/GUIDE_INSTALLATION.md) : installer, mettre à jour, désinstaller ;
- [docs/GUIDE_UTILISATEUR.md](docs/GUIDE_UTILISATEUR.md) : le travail de tous les jours, par secteur ;
- [docs/GUIDE_ADMINISTRATION.md](docs/GUIDE_ADMINISTRATION.md) : comptes, sauvegardes, restauration,
  récupération du Super Admin ;
- [docs/MIGRATION_GTV_STOCK.md](docs/MIGRATION_GTV_STOCK.md) : reprise des données de GTV Stock ;
- [docs/RAPPORT_VALIDATION.md](docs/RAPPORT_VALIDATION.md) : ce qui a été vérifié, et comment ;
- [PROCEDURE_GTV_GESTION.txt](PROCEDURE_GTV_GESTION.txt) : toutes les commandes, pas à pas.

## 1. Utilisation

### Premier lancement

Il n'existe aucun compte par défaut. Au premier lancement, un assistant propose :
1. une installation neuve, ou la reprise des données de GTV Stock (dossier `%APPDATA%\GTVStock`
   détecté sur le poste, ou archive `.zip` de sauvegarde de GTV Stock) ;
2. la création du compte Super Admin ;
3. l'affichage, une seule fois, d'un **code de récupération** à imprimer ou recopier. Il permet de
   redéfinir le mot de passe du Super Admin depuis l'écran de connexion s'il est perdu.

### Où sont les données ?

```
%LOCALAPPDATA%\GTVGestion\
  app\                          programme (installateur)
  data\auth\gtv_auth.db         comptes, sessions, paramètres, journal de sécurité
  data\magasin\gtv_magasin.db   matériel, emprunteurs, mouvements, inventaires
  data\informatique\gtv_informatique.db   parc, agents, interventions, logiciels
  files\magasin\photos\         photos du matériel
  files\informatique\pieces_jointes\       factures, rapports d'intervention…
  backups\                      sauvegardes (.zip)
  logs\                         journal technique (gtvgestion.log)
  config\                       réglages locaux
```

Le chemin exact est affiché dans « À propos ». Au premier lancement, l'accès au dossier est réservé à
l'utilisateur Windows, à SYSTEM et aux administrateurs du poste.

### Sécurité

- Rôles par secteur, vérifiés par le serveur à chaque action (pas seulement dans l'interface) :
  Magasin (administrateur, magasinier, chef/consultation, consultation) et Informatique
  (administrateur, technicien, consultation). Un compte a au plus un rôle par secteur.
- Mot de passe provisoire à changer à la première connexion.
- Blocage après plusieurs échecs (5 en 15 minutes par défaut), conservé même si l'application redémarre.
- Déconnexion après inactivité (30 minutes par défaut) et au bout de 8 heures.
- Toute action est tracée : journal de sécurité et journal de chaque secteur, consultables ensemble
  par le Super Admin.

### Sauvegardes

Une archive contient les trois bases, les photos, les pièces jointes et un manifeste avec l'empreinte
SHA-256 de chaque fichier. Elle est relue et contrôlée juste après sa création. Une copie externe
(clé USB ou dossier réseau) peut être faite à chaque sauvegarde, avec vérification. Sans copie
externe, une panne du disque emporte les données **et** les sauvegardes : le tableau de bord du
Super Admin le signale en rouge.

La restauration se confirme en tapant `RESTAURER`. L'état actuel est sauvegardé juste avant ; si un
contrôle échoue, rien n'est changé. Si une base est absente ou endommagée au démarrage, une page de
secours propose de restaurer une sauvegarde sans passer par la connexion.

## 2. Développement

### Arborescence

```
backend/
  app/auth/         comptes, sessions, rôles, récupération, journal de sécurité (base Auth)
  app/magasin/      reprise de GTV Stock (base Magasin)
  app/informatique/ parc informatique (base Informatique)
  app/admin/        tableau de bord général, sauvegardes, import GTV Stock, à propos
  app/bases/        moteurs SQLite, migrations versionnées, contrôles au démarrage
  app/core/         permissions, sécurité, erreurs, rapports PDF
  desktop.py        point d'entrée de l'exécutable (fenêtre pywebview)
  outils/           generer_types_ts.py (types TypeScript tirés de l'API),
                    charger_donnees_essai.py (racine de données d'essai)
  tests/            pytest
frontend/           Vite + React 18 + TypeScript strict + Tailwind (HashRouter), tests vitest
assets/  installer/  packaging/  gtvgestion.spec  gtvgestion-onedir.spec  build.bat
docs/               guides, manuel PDF illustré, rapport de validation
docs/historique/    procédure de GTV Stock 1.1 (projet de départ)
```

### Prérequis

- Python 3.12, avec `uv` (ou `py -3.12 -m venv`).
- Node.js 18 ou plus récent.
- Pour l'installateur seulement : Inno Setup 6.

Les commandes sont pour l'invite de commandes Windows (cmd) : chemins avec `\`.

### Installation

```bat
uv venv --python 3.12 backend\.venv
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt
cd frontend
npm ci
```

### Lancer en développement (2 terminaux)

```bat
REM Terminal 1 : API sur http://127.0.0.1:8000, données dans .\data (ou GTVGESTION_DATA_DIR)
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

REM Terminal 2 : interface sur http://localhost:5173
cd frontend
npm run dev
```

En développement, l'assistant de premier lancement s'ouvre sur une base vide. Le tableau de bord du
Magasin propose ensuite « Charger les données de démo » (Magasin et Informatique). La documentation
de l'API est sur <http://127.0.0.1:8000/api/docs>.

Pour essayer l'exécutable sur des données fictives sans toucher aux données réelles :

```bat
cd backend
.venv\Scripts\python -I outils\charger_donnees_essai.py
```

Le script remplit `%LOCALAPPDATA%\GTVGestion_essai` (Magasin, Informatique avec prêts en retard,
interventions, logiciels à échéance) et crée cinq comptes par rôle. Leur mot de passe provisoire
est dans `COMPTES_ESSAI.txt`, dans ce dossier. Le Super Admin se crée par l'assistant. Lancez
l'application avec `Lancer GTV Gestion (essai).bat`, au même endroit. Le dossier réel
`%LOCALAPPDATA%\GTVGestion` est refusé par le script. Relancer le script n'ajoute rien en double.

Après une modification d'un schéma de l'API, régénérez les types du frontend :

```bat
cd backend
.venv\Scripts\python outils\generer_types_ts.py
```

### Tests

```bat
REM Backend : 170 tests, données dans un dossier temporaire, aucune connexion réseau
cd backend
.venv\Scripts\python -m pytest -q

REM Frontend : règles, droits d'accès, menu et déconnexion (vitest), puis TypeScript strict et build
cd frontend
npm test
npm run build
```

### Variables d'environnement (préfixe `GTVGESTION_`)

| Variable | Rôle |
|---|---|
| `GTVGESTION_DATA_DIR` | racine des données (sinon `%LOCALAPPDATA%\GTVGestion`, ou `.\data` en développement) |
| `GTVGESTION_GTVSTOCK_DIR` | dossier GTV Stock à importer (sinon `%APPDATA%\GTVStock`) |
| `GTVGESTION_AUTO_SAUVEGARDE` | `0` pour couper la sauvegarde automatique (tests) |
| `GTVGESTION_PROTEGER_DOSSIER` | `0` pour ne pas restreindre les droits du dossier |
| `GTVGESTION_BCRYPT_ROUNDS` | coût bcrypt (12 par défaut, abaissé dans les tests) |
| `GTVGESTION_DEV` | `1` pour activer la documentation de l'API et les données de démo dans l'exe |

Les réglages fonctionnels (inactivité, blocage, sauvegardes, copie externe, seuil de
renouvellement) sont dans la base Auth et se modifient dans Administration > Paramètres.

### Construire l'exécutable

```bat
build.bat
```

Étapes : environnement Python, icône, tests backend, `npm ci`, tests frontend, build frontend,
`gtvgestion.spec` (exe unique), `gtvgestion-onedir.spec` (dossier pour l'installateur), installateur
Inno Setup s'il est présent, puis `dist\SHA256SUMS.txt`.

Résultats dans `dist\` :
- `GTVGestion.exe` : version portable, un seul fichier ;
- `GTVGestion\` : version dossier ;
- `GTVGestion-Setup-2.0.0.exe` : l'installateur (si Inno Setup 6 est installé) ;
- `SHA256SUMS.txt` : empreintes à comparer avec `certutil -hashfile <fichier> SHA256`.

Les exécutables ne sont pas signés (pas de certificat de signature de code) : Windows SmartScreen
peut afficher un avertissement au premier lancement.

La version est dans `backend/app/__init__.py`, `frontend/package.json`, `assets/version_info.txt` et
`installer/gtvgestion.iss`.

## 3. Décisions techniques

| Sujet | Décision |
|---|---|
| Trois bases | Une base par périmètre, sans lien SQL entre elles. Un secteur ne connaît l'utilisateur que par son identifiant et son nom recopié. Le journal de chaque base est écrit dans la même transaction que l'action. |
| SQLite | WAL, `synchronous=FULL`, clés étrangères actives, `busy_timeout` de 5 s. Une base occupée renvoie 503 « Base occupée, réessayez ». `quick_check` et contrôle des clés étrangères au démarrage. |
| Migrations | Table `schema_version` et liste ordonnée de migrations par base (pas d'Alembic à embarquer). |
| Sessions | Jeton aléatoire côté serveur, seule son empreinte SHA-256 est stockée. Révoqué à la déconnexion, à la désactivation du compte, à un changement de droits et à une restauration. |
| Mots de passe | bcrypt, 72 octets au plus, au moins 8 caractères avec une lettre et un chiffre. |
| Horloge | Un recul de plus de 10 minutes ou une avance de plus d'un an est journalisé et signalé au Super Admin. |
| PDF | reportlab (pur Python), logo embarqué. Les bons de sortie restent imprimés en HTML. |
| Fenêtre | pywebview sur WebView2. Titre « GTV Gestion (hors ligne) », verrou d'instance `Local\GTVGestion_InstanceUnique`. |
| Coexistence | Programme dans `%LOCALAPPDATA%\GTVGestion\app`, identifiant d'installation propre. Rien n'est écrit dans les dossiers de l'application Electron ni dans `%APPDATA%\GTVStock`. |
