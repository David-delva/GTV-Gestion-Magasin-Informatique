"""Rôles par secteur et matrice rôle → permissions (définie dans le code, consultable par le Super Admin).

Un compte reçoit au plus un rôle par secteur. Le Super Admin a toutes les permissions.
Chaque route du backend exige une permission précise : masquer un bouton ne suffit jamais.
"""
from __future__ import annotations

from typing import Literal

Secteur = Literal["magasin", "informatique", "rh"]
SECTEURS: tuple[Secteur, ...] = ("magasin", "informatique", "rh")

ROLES_PAR_SECTEUR: dict[str, tuple[str, ...]] = {
    "magasin": ("admin_magasin", "magasinier", "chef_magasin", "consultation"),
    "informatique": ("admin_informatique", "technicien", "consultation"),
    "rh": ("admin_rh", "gestionnaire_rh", "chef_service"),
}

LIBELLES_ROLES: dict[str, str] = {
    "super_admin": "Super Admin",
    "admin_magasin": "Administrateur Magasin",
    "magasinier": "Magasinier",
    "chef_magasin": "Chef / Consultation Magasin",
    "admin_informatique": "Administrateur Informatique",
    "technicien": "Technicien Informatique",
    "admin_rh": "Administrateur RH",
    "gestionnaire_rh": "Gestionnaire RH",
    "chef_service": "Chef de service",
    "consultation": "Consultation",
}

PERMISSIONS: dict[str, str] = {
    # Magasin
    "magasin.lecture": "Consulter le catalogue, les mouvements, les inventaires et les statistiques du Magasin",
    "magasin.exports": "Exporter (Excel, PDF) et imprimer bons et rapports du Magasin",
    "magasin.gestion": "Créer et modifier le matériel, les catégories, les photos et les codes-barres",
    "magasin.mouvements": "Enregistrer les sorties et les retours",
    "magasin.emprunteurs": "Créer et modifier les emprunteurs",
    "magasin.reservations": "Créer, modifier, annuler et honorer les réservations de matériel",
    "magasin.inventaire": "Mener un inventaire du Magasin (démarrer, scanner, clôturer)",
    "magasin.administration": "Supprimer du matériel ou une catégorie, consulter le journal du Magasin",
    # Informatique
    "informatique.lecture": "Consulter le parc informatique, les affectations, la maintenance et les rapports",
    "informatique.exports": "Exporter (Excel, PDF) les rapports du parc informatique",
    "informatique.gestion": "Créer et modifier les équipements, types, agents, logiciels et pièces jointes",
    "informatique.affectations": "Affecter les équipements et enregistrer leurs mouvements",
    "informatique.maintenance": "Gérer les demandes d'intervention et la maintenance",
    "informatique.inventaire": "Mener un inventaire du parc informatique",
    "informatique.administration": "Supprimer des équipements, consulter le journal Informatique",
    # Ressources humaines
    "rh.lecture": "Consulter les dossiers du personnel : agents, contrats, documents",
    "rh.gestion": "Créer et modifier les dossiers, les contrats et les documents ; mettre à la corbeille",
    "rh.planning": "Organiser le planning (un chef de service : son service seulement)",
    "rh.validation": "Valider ou refuser gardes et absences (un chef de service : son service seulement)",
    "rh.paiement": "Valider les primes et enregistrer leur paiement",
    "rh.exports": "Exporter (Excel, PDF) les états du personnel",
    "rh.administration": "Gérer les comptes RH, les réglages et la corbeille, consulter le journal RH",
    # Administration générale (Super Admin)
    "admin.tableau_bord": "Tableau de bord général (indicateurs de tous les secteurs)",
    "admin.comptes": "Créer, modifier, désactiver les comptes et attribuer les rôles",
    "admin.journaux": "Consulter les journaux d'activité et les événements de sécurité",
    "admin.parametres": "Modifier les paramètres de l'application",
    "admin.creer_sauvegarde": "Créer une sauvegarde et consulter la liste des sauvegardes",
    "admin.sauvegardes": "Restaurer, télécharger, copier, supprimer des sauvegardes et importer des données",
}

# Les administrateurs de secteur peuvent lancer une sauvegarde, sans plus : une archive contient les
# quatre bases (comptes compris), donc la télécharger ou la restaurer reste réservé au Super Admin.
SAUVEGARDE_SECTEUR = frozenset({"admin.creer_sauvegarde"})

MATRICE: dict[str, dict[str, frozenset[str]]] = {
    "magasin": {
        "admin_magasin": frozenset(p for p in PERMISSIONS if p.startswith("magasin.")) | SAUVEGARDE_SECTEUR,
        "magasinier": frozenset({
            "magasin.lecture", "magasin.exports", "magasin.gestion", "magasin.mouvements",
            "magasin.emprunteurs", "magasin.inventaire", "magasin.reservations",
        }),
        "chef_magasin": frozenset({"magasin.lecture", "magasin.exports"}),
        "consultation": frozenset({"magasin.lecture"}),
    },
    "informatique": {
        "admin_informatique": frozenset(p for p in PERMISSIONS if p.startswith("informatique.")) | SAUVEGARDE_SECTEUR,
        "technicien": frozenset({
            "informatique.lecture", "informatique.exports", "informatique.gestion",
            "informatique.affectations", "informatique.maintenance", "informatique.inventaire",
        }),
        "consultation": frozenset({"informatique.lecture"}),
    },
    "rh": {
        "admin_rh": frozenset(p for p in PERMISSIONS if p.startswith("rh.")) | SAUVEGARDE_SECTEUR,
        "gestionnaire_rh": frozenset({
            "rh.lecture", "rh.gestion", "rh.planning", "rh.validation", "rh.paiement", "rh.exports",
        }),
        "chef_service": frozenset({"rh.planning", "rh.validation"}),
    },
}

TOUTES_LES_PERMISSIONS = frozenset(PERMISSIONS)


def permissions_de(super_admin: bool, roles: dict[str, str]) -> frozenset[str]:
    if super_admin:
        return TOUTES_LES_PERMISSIONS
    resultat: set[str] = set()
    for secteur, role in roles.items():
        resultat |= MATRICE.get(secteur, {}).get(role, frozenset())
    return frozenset(resultat)


def role_valide(secteur: str, role: str) -> bool:
    return role in ROLES_PAR_SECTEUR.get(secteur, ())
