# Reprendre les données de GTV Stock 1.1.0

GTV Gestion peut reprendre tout ce que contenait GTV Stock : matériel, catégories, emprunteurs,
mouvements, inventaires, journal, photos et comptes de connexion.

## Quand et d'où

- **Depuis l'assistant de premier lancement**, avant la création du Super Admin.
- **Plus tard, depuis Administration > Sauvegardes**, tant que la base Magasin est vide.

Deux sources possibles :
- le dossier de GTV Stock sur le poste, `%APPDATA%\GTVStock`, détecté automatiquement ;
- une archive `.zip` de sauvegarde faite par GTV Stock (utile pour reprendre les données d'un autre
  poste).

## La source n'est jamais modifiée

Les fichiers de GTV Stock sont d'abord copiés dans un dossier de préparation. Toute la reprise se fait
sur cette copie. GTV Stock reste installé et utilisable ; vous le désinstallerez quand la reprise sera
validée.

## Correspondances

| GTV Stock | GTV Gestion |
|---|---|
| catégories, matériels, mouvements, inventaires | base Magasin, mêmes identifiants, mêmes références et codes-barres |
| utilisateurs (personnes qui empruntent) | emprunteurs du Magasin, mêmes identifiants |
| comptes qui se connectent | comptes de la base Auth, avec le même mot de passe (même empreinte bcrypt) |
| rôle admin / magasinier / chef | Administrateur Magasin / Magasinier / Chef-Consultation Magasin |
| journal | réparti : connexions, mots de passe et sauvegardes dans le journal de sécurité, le reste dans le journal du Magasin |
| `images\<id>\` | `files\magasin\photos\<id>\` |

Personne ne devient Super Admin par l'import. L'ancien administrateur de GTV Stock devient
Administrateur Magasin. Si, dans l'assistant, vous créez le Super Admin avec **la même adresse
e-mail** que cet administrateur, ce compte devient le Super Admin.

**Comptes désactivés.** Un compte qui utilisait encore le mot de passe d'origine livré avec GTV Stock
est désactivé à l'import : ce mot de passe figurait dans la documentation, il n'est donc pas secret. Le
Super Admin le réactive en lui donnant un mot de passe provisoire (Administration > Comptes, bouton
clé, puis Réactiver).

## Contrôles

Avant d'installer quoi que ce soit, GTV Gestion compare la source et le résultat :
- nombre de lignes par table ;
- ensemble des références et des codes-barres ;
- prêts en cours ;
- somme des valeurs d'achat ;
- nombre et taille des photos.

S'il y a le moindre écart, **rien n'est installé** et l'écran affiche les écarts. Sinon les nouvelles
données remplacent les bases vides, avec retour arrière automatique si le contrôle final échoue.

Le rapport complet (compteurs, contrôles, comptes repris et désactivés) s'affiche à l'écran et est
enregistré dans `%LOCALAPPDATA%\GTVGestion\logs\migration_<date>.json`.

## Après la reprise

1. Connectez-vous avec le Super Admin.
2. Vérifiez quelques fiches de matériel, les prêts en cours et les photos.
3. Dans Administration > Comptes, réactivez les comptes désactivés avec un mot de passe provisoire.
4. Configurez la copie externe des sauvegardes (Administration > Paramètres), puis faites une
   sauvegarde.
5. Quand tout est validé, vous pouvez désinstaller GTV Stock. Ses données restent dans
   `%APPDATA%\GTVStock` tant que vous ne les supprimez pas vous-même.
