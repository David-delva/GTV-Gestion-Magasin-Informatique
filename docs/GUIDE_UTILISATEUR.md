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

## Douchette

La douchette se comporte comme un clavier : elle tape le code puis « Entrée ». Placez le curseur
dans le champ de recherche ou de scan avant de scanner. Un bip aigu confirme un scan d'inventaire,
un double bip grave signale un problème (code inconnu, déjà scanné).
