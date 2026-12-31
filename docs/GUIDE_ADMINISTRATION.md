# Administrer GTV Gestion

Ce guide est pour la personne qui a le compte **Super Admin**.

## Premier lancement

GTV Gestion n'a aucun compte par défaut. Tant qu'aucun Super Admin n'existe, l'application ouvre un
assistant :

1. **Nouvelle installation** ou **reprise de GTV Stock 1.1.0**. La reprise lit le dossier
   `%APPDATA%\GTVStock` s'il est trouvé sur le poste, ou une archive `.zip` de sauvegarde de GTV Stock.
   Elle est décrite dans [MIGRATION_GTV_STOCK.md](MIGRATION_GTV_STOCK.md).
2. **Compte Super Admin** : nom, adresse e-mail, mot de passe (8 caractères au moins, avec une lettre
   et un chiffre). Si vous reprenez l'adresse de l'ancien administrateur de GTV Stock, ce compte
   devient le Super Admin.
3. **Code de récupération** au format `XXXX-XXXX-XXXX-XXXX`. Il ne s'affiche qu'une fois.
   Imprimez-le ou recopiez-le, puis rangez-le sous clé, loin du poste. L'assistant ne continue
   qu'après la case « J'ai imprimé ou recopié ce code ».

## Mot de passe du Super Admin perdu

Sur l'écran de connexion, cliquez sur « Mot de passe Super Admin oublié ? » et saisissez :
l'adresse e-mail du Super Admin, le code de récupération et un nouveau mot de passe.

Ensuite :
- toutes les sessions ouvertes de ce compte sont fermées ;
- l'ancien code ne marche plus, un **nouveau code** s'affiche : rangez-le à son tour ;
- l'opération est inscrite au journal de sécurité. Les essais ratés comptent pour le blocage.

Vous pouvez aussi générer un nouveau code à tout moment depuis « Mon compte » (par exemple si l'ancien
a pu être vu). L'ancien devient alors inutilisable.

Si le code est perdu aussi, un autre compte Super Admin peut définir un mot de passe provisoire. C'est
une bonne raison d'avoir **deux** comptes Super Admin, tenus par deux personnes.

## Comptes et rôles

Administration > Comptes.

- Chaque compte a au plus un rôle dans le Magasin et un rôle dans l'Informatique. Sans rôle dans un
  secteur, le compte ne le voit pas.
- La case « Super Admin » donne tous les droits, y compris la restauration. Réservez-la à peu de
  personnes.
- Un nouveau compte reçoit un mot de passe provisoire : la personne doit le changer à sa première
  connexion. Le bouton clé définit un nouveau mot de passe provisoire (compte oublié ou bloqué).
- Désactiver un compte ferme ses sessions. Son historique reste dans les journaux.
- Changer les droits d'un compte ferme ses sessions : il se reconnecte avec ses nouveaux droits.

Administration > Rôles affiche, en lecture seule, ce que chaque rôle permet.

| Rôle | Secteur | Peut |
|---|---|---|
| Administrateur Magasin | Magasin | tout le Magasin, y compris suppression et journal ; lancer une sauvegarde |
| Magasinier | Magasin | matériel, sorties et retours, emprunteurs, inventaire, exports |
| Chef / Consultation Magasin | Magasin | consulter, exporter, imprimer |
| Consultation | Magasin | consulter |
| Administrateur Informatique | Informatique | tout le parc, y compris suppression et journal ; lancer une sauvegarde |
| Technicien Informatique | Informatique | équipements, affectations, maintenance, logiciels, inventaire, exports |
| Consultation | Informatique | consulter |

## Paramètres

Administration > Paramètres. Chaque modification est journalisée.

| Réglage | Par défaut |
|---|---|
| Déconnexion après inactivité | 30 minutes (5 à 480) |
| Échecs avant blocage / fenêtre de comptage / durée du blocage | 5 / 15 min / 5 min |
| Sauvegarde automatique | toutes les 24 h |
| Sauvegardes automatiques conservées | 30 (les manuelles ne sont jamais supprimées automatiquement) |
| Copie externe | aucune : **à configurer** |
| Renouvellement conseillé des équipements | après 5 ans |

## Sauvegardes

Administration > Sauvegardes.

Les administrateurs Magasin et Informatique peuvent aussi ouvrir cet écran et cliquer sur « Sauvegarder
maintenant ». Une archive contient les données des deux secteurs et les comptes : la télécharger, la
copier, la supprimer ou la restaurer reste réservé au Super Admin.

Une archive `gtvgestion_AAAAMMJJ_HHMMSS_<type>.zip` contient les trois bases, les photos, les pièces
jointes et un manifeste (version, compteurs, empreinte SHA-256 de chaque fichier). Elle est relue et
contrôlée juste après sa création.

**Copie externe.** Dans Paramètres, indiquez un dossier sur une clé USB, un disque externe ou un
partage réseau (par exemple `E:\Sauvegardes GTV` ou `\\serveur\partage\GTV`), puis cliquez sur
« Tester ». Chaque sauvegarde y est ensuite copiée et vérifiée. Si la copie échoue (clé absente,
partage injoignable), un bandeau rouge l'indique et l'échec est journalisé. Le bouton « Copier » d'une
ligne relance la copie d'une archive.

Une sauvegarde qui reste sur le poste ne protège pas contre une panne du disque ou un vol.

## Restaurer

1. Administration > Sauvegardes, bouton « Restaurer » d'une archive, ou « Restaurer depuis un fichier »
   pour une archive copiée ailleurs.
2. Tapez `RESTAURER` pour confirmer.
3. GTV Gestion sauvegarde l'état actuel, extrait l'archive à part, contrôle le manifeste, les
   empreintes, l'intégrité des bases et leur version, puis remplace les données. En cas de problème à
   n'importe quelle étape, il revient à l'état d'avant.
4. Toutes les sessions sont fermées : tout le monde se reconnecte.

**Si l'application ne démarre plus** (base absente, verrouillée ou endommagée), elle affiche une page
de secours au lieu de l'écran de connexion. Le bouton « Restaurer une sauvegarde » ouvre un sélecteur
de fichier ; les données en place sont d'abord copiées dans `backups\donnees_avant_secours_<date>`.
Relancez ensuite GTV Gestion.

## Journaux

Administration > Journaux regroupe le journal de sécurité (connexions, échecs, blocages, comptes,
paramètres, sauvegardes, restaurations) et les journaux du Magasin et de l'Informatique, triés par
date. Filtres : secteur, action, recherche, période.

## Alerte d'horloge

Si l'heure de Windows recule de plus de 10 minutes ou avance de plus d'un an, le tableau de bord
l'affiche. Vérifiez la date et l'heure du poste, puis cliquez sur « J'ai vérifié l'heure ». Une heure
fausse fausserait les dates de sortie, de retour et les journaux.

## Déplacer les données

Par défaut les données sont dans `%LOCALAPPDATA%\GTVGestion`. Pour les placer ailleurs, créez le
fichier `%LOCALAPPDATA%\GTVGestion\config\emplacement.json` :

```json
{ "racine": "D:\\GTVGestion" }
```

Fermez GTV Gestion, copiez les dossiers `data`, `files`, `backups` vers le nouvel emplacement, puis
relancez. « À propos » affiche le dossier utilisé.
