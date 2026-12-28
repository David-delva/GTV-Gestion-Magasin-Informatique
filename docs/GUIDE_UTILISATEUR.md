# Utiliser GTV Gestion

## Se connecter

Ouvrez « GTV Gestion (hors ligne) » et connectez-vous avec l'adresse e-mail et le mot de passe donnés
par le Super Admin. À la première connexion, choisissez votre propre mot de passe (8 caractères au
moins, avec une lettre et un chiffre).

Le menu de gauche ne montre que les secteurs et les écrans auxquels votre rôle donne accès.

Après plusieurs mots de passe faux, l'identifiant est bloqué quelques minutes. Sans activité pendant
30 minutes (réglage du Super Admin), la session se ferme : reconnectez-vous.

## Magasin

**Matériel.** Chaque matériel a une référence (`GTV-CAM-016`…) et un code-barre EAN-13 imprimable en
étiquette. Dans la liste, scannez une étiquette avec la douchette : la fiche s'ouvre.

**Sortie.** Mouvements > Nouvelle sortie : choisissez l'emprunteur, scannez le matériel, indiquez le
retour prévu, puis imprimez le bon de sortie. Une sortie ne peut pas être datée dans le futur ;
elle peut être antidatée de 90 jours au plus.

**Retour.** Scannez le matériel, indiquez son état au retour, imprimez le bon de retour si besoin.
Les prêts en retard apparaissent en rouge sur le tableau de bord et dans une alerte à la connexion.

**Réservations.** Magasin > Réservations > Nouvelle réservation : choisissez l'emprunteur, le motif
(émission, tournage), le début et la fin, puis ajoutez le matériel en le scannant ou en le cherchant.
La disponibilité de chaque matériel s'affiche aussitôt :
- coche verte : libre sur la période ;
- triangle orange : réservable, mais le matériel est en prêt avec un retour prévu après le début
  (ou en retard) : vérifiez qu'il rentre à temps ;
- croix rouge : déjà réservé par une autre équipe sur une période qui chevauche, ou en réparation /
  hors service. La réservation est refusée tant que ce matériel reste dans la liste.

Deux réservations peuvent se suivre : l'une peut commencer à l'heure exacte où l'autre finit.

Le jour J, ouvrez la réservation et cliquez sur « Sortir maintenant » : chaque matériel est sorti au
nom de l'emprunteur, avec un retour prévu à la fin de la réservation (bon de sortie habituel). La
sortie est possible à partir de 2 jours avant le début. Si un matériel n'est plus disponible, les
autres sont quand même sortis et le problème est signalé. « Liste de préparation » imprime la liste à
cocher et à signer.

Une réservation confirmée dont rien n'a été sorti 24 h après son début passe « non honorée » : elle
continue de bloquer le matériel. Annulez-la pour le libérer.

Une sortie ordinaire d'un matériel réservé par une autre équipe sur la période du prêt est refusée.
Raccourcissez le prêt, sortez le matériel au nom de l'équipe qui l'a réservé ou annulez la
réservation.

**Planning.** Magasin > Planning montre une ligne par matériel et une barre par réservation (bleu),
prêt en cours (vert), prêt en retard (rouge), prêt rendu (gris) ou réservation non honorée (hachures
orange). Affichage semaine, 2 semaines ou mois ; flèches pour changer de période. Cliquez sur une barre
pour ouvrir la réservation. Glissez sur une ligne pour réserver ce matériel sur les jours couverts.
Les réservations du jour apparaissent aussi sur le tableau de bord (« À préparer aujourd'hui ») et
dans la cloche de notifications. La fiche d'un matériel liste ses réservations à venir.

**Inventaire.** Démarrez un inventaire puis scannez tout le matériel présent. Les manquants et les
écarts d'état apparaissent à la clôture.

**Rapports.** Activité d'une période (sorties, retours, retards, matériel le plus demandé), en Excel,
en PDF ou à l'impression. « État du stock PDF » donne l'état complet du magasin à ce jour.

## Informatique

**Parc.** Chaque équipement a un identifiant (`GTV-IT-PC-001`) attribué selon son type, et un
code-barre EAN-13 qui commence par 21. La fiche regroupe configuration, garantie, historique,
interventions, logiciels installés et pièces jointes (factures, bons de livraison…).

**États.** Un équipement est en stock, en service, en prêt, en maintenance ou réformé. Les actions
proposées sur la fiche dépendent de l'état :

| État | Actions |
|---|---|
| En stock | Affecter, Prêter, Réformer, Signaler une intervention |
| En service | Transférer, Retour en stock (ou mise en réserve), Signaler une intervention |
| En prêt | Retour de prêt, Signaler une intervention |
| En maintenance | clôturer l'intervention en cours |

**Affectations.** Un équipement s'affecte à un agent, à un service, ou aux deux. Un prêt a toujours
un agent et une date de retour ; les prêts en retard sont signalés.

**Maintenance.** Une intervention (panne, maintenance préventive, installation) peut immobiliser
l'équipement : il passe « en maintenance » jusqu'à la clôture. À la clôture :
- « Réparé » : l'équipement reprend l'état qu'il avait avant ;
- « Irréparable » : l'équipement est réformé.

**Logiciels.** Pour chaque logiciel : type de licence, nombre de licences, date d'expiration. Un
logiciel installé sur plus de postes qu'il n'a de licences est signalé en rouge, une licence qui
expire bientôt en orange.

**Agents.** Les personnes qui reçoivent du matériel informatique. Elles n'ont pas d'accès à
l'application.

**Inventaire.** Démarrez un inventaire, puis scannez chaque équipement sur place. Le champ
« Emplacement constaté » reste rempli d'un scan à l'autre : pratique pour pointer une salle entière.
À la clôture, vous pouvez remplacer l'emplacement enregistré par l'emplacement constaté.

**Rapports.** Interventions d'une période, pannes par type, équipements les plus en panne, coût de la
maintenance, valeur du parc. Exports Excel (parc, affectations, interventions, logiciels) et PDF
(rapport de période, état complet du parc).

## Listes : tri, sélection et actions en masse

Cliquez sur le titre d'une colonne pour trier la liste : un clic trie par ordre croissant, un 2e clic
par ordre décroissant, un 3e clic revient à l'ordre habituel. Le tri reste dans l'adresse de l'écran :
il est conservé quand vous revenez en arrière.

Dans les listes Matériel et Équipements, cochez des lignes (la case de l'en-tête coche toute la page).
La sélection reste active quand vous changez de page. Une barre apparaît en bas de l'écran :
- **Étiquettes** : imprime les étiquettes code-barre de la sélection ;
- **Excel / PDF** : exporte seulement les lignes cochées ;
- **Modifier…** : change en une fois l'état, l'emplacement ou la catégorie du matériel (l'emplacement,
  le service ou le type des équipements). La modification est refusée en entier si un élément ne
  peut pas être modifié, par exemple un matériel en prêt. Chaque élément modifié est inscrit au
  journal.

L'état d'un équipement informatique ne se change pas en masse : il dépend des affectations, prêts et
interventions.

## Recherche globale (Ctrl+K)

Appuyez sur **Ctrl+K**, ou cliquez sur « Rechercher… » en haut de l'écran, depuis n'importe quel
écran. Tapez au moins 2 caractères : matériel, emprunteurs, réservations, équipements, agents,
interventions, logiciels et comptes s'affichent par groupe, selon vos droits. Pour retrouver un bon de
sortie, tapez son numéro : S-000147, ou seulement 147. Flèches haut et bas pour choisir, Entrée pour
ouvrir, Échap pour fermer.

Sans saisie, la palette propose vos dernières recherches et des actions rapides (nouvelle sortie,
nouvelle réservation, planning, ajouter du matériel…).

Scannez une étiquette avec la palette ouverte : la fiche du matériel ou de l'équipement s'ouvre
directement.

## Douchette

La douchette se comporte comme un clavier : elle tape le code puis « Entrée ». Placez le curseur
dans le champ de recherche ou de scan avant de scanner. Un bip aigu confirme un scan d'inventaire,
un double bip grave signale un problème (code inconnu, déjà scanné).
