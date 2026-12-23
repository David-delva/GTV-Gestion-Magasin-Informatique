# Installer GTV Gestion (hors ligne)

## Ce qu'il faut

- Windows 10 ou 11, 64 bits.
- Le runtime Microsoft Edge WebView2. Il est présent sur Windows 11 et sur les Windows 10 à jour.
  S'il manque, GTV Gestion l'indique au lancement.
- Aucun droit administrateur, aucune connexion Internet.

## Deux façons de l'installer

**Installateur** (`GTVGestion-Setup-2.0.0.exe`, conseillé) : il copie le programme dans
`%LOCALAPPDATA%\GTVGestion\app`, crée le raccourci « GTV Gestion (hors ligne) » dans le menu
Démarrer et, si vous le cochez, sur le Bureau.

**Version portable** (`GTVGestion.exe`) : un seul fichier, à poser où vous voulez et à lancer
directement. Le démarrage est un peu plus lent (le programme se décompresse à chaque lancement). Les
données vont au même endroit que pour l'installateur.

## Vérifier le fichier reçu

Le fichier `SHA256SUMS.txt` livré avec les exécutables donne leur empreinte. Dans l'invite de
commandes :

```bat
certutil -hashfile GTVGestion-Setup-2.0.0.exe SHA256
```

L'empreinte affichée doit être identique à celle de `SHA256SUMS.txt`. Sinon, le fichier a été abîmé
ou modifié : ne l'utilisez pas.

Les exécutables ne sont pas signés. Au premier lancement, Windows SmartScreen peut afficher
« Windows a protégé votre ordinateur » : cliquez sur « Informations complémentaires » puis
« Exécuter quand même », après avoir vérifié l'empreinte.

## Premier lancement

Voir [GUIDE_ADMINISTRATION.md](GUIDE_ADMINISTRATION.md), section « Premier lancement » : création du
Super Admin, code de récupération, reprise éventuelle de GTV Stock.

## Cohabitation avec l'autre « GTV Gestion »

Certains postes ont déjà une application Electron nommée « GTV Gestion » (version 2.0.2). Les deux
programmes sont indépendants :

| | GTV Gestion (hors ligne) | GTV Gestion Electron |
|---|---|---|
| Programme | `%LOCALAPPDATA%\GTVGestion\app` | `%LOCALAPPDATA%\Programs\GTV Gestion` |
| Données | `%LOCALAPPDATA%\GTVGestion` | `%APPDATA%\GTV Gestion` |
| Raccourci | « GTV Gestion (hors ligne) » | « GTV Gestion » |

Installer, mettre à jour ou désinstaller l'un ne touche pas à l'autre.

## Mettre à jour

Lancez l'installateur de la nouvelle version. S'il trouve GTV Gestion ouvert, il demande de le
fermer. Les données ne sont pas modifiées par l'installateur ; si la nouvelle version change la
structure d'une base, elle la met à jour à son premier démarrage. Faites une sauvegarde avant, par
prudence.

## Désinstaller

Paramètres Windows > Applications > « GTV Gestion (hors ligne) » > Désinstaller.

À la fin, une question demande s'il faut supprimer aussi les données. La réponse par défaut est
**Non**. Si vous répondez Oui, une seconde confirmation est demandée. Même dans ce cas, le dossier
`backups` (les sauvegardes) est conservé. Une désinstallation silencieuse ne supprime jamais les
données.
