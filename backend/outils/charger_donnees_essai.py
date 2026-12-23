"""Prépare une racine de données d'ESSAI remplie de données de démonstration (Magasin et Informatique).

Usage (depuis backend) :
    .venv\\Scripts\\python.exe -I outils\\charger_donnees_essai.py [racine]

Racine par défaut : %LOCALAPPDATA%\\GTVGestion_essai. Le dossier réel (%LOCALAPPDATA%\\GTVGestion) est
refusé : l'import de GTV Stock y exige une base Magasin vide.

Aucun Super Admin n'est créé : au premier lancement, l'assistant le crée avec le mot de passe de votre
choix. Des comptes par rôle sont créés avec un mot de passe provisoire aléatoire, écrit dans
COMPTES_ESSAI.txt à la racine d'essai (à changer à la première connexion).
Un lanceur « Lancer GTV Gestion (essai).bat » est écrit au même endroit.
"""
from __future__ import annotations

import os
import secrets
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
PROJET = BACKEND.parent

COMPTES = (
    ("Paul Magasinier", "magasinier@essai.gtv", "magasin", "magasinier"),
    ("Odile Chef Magasin", "chef.magasin@essai.gtv", "magasin", "chef_magasin"),
    ("Luc Technicien", "technicien@essai.gtv", "informatique", "technicien"),
    ("Anne Admin Informatique", "admin.info@essai.gtv", "informatique", "admin_informatique"),
    ("Marc Consultation", "consultation@essai.gtv", None, "consultation"),
)


def racine_cible() -> Path:
    local = Path(os.environ["LOCALAPPDATA"])
    racine = Path(sys.argv[1]) if len(sys.argv) > 1 else local / "GTVGestion_essai"
    racine = racine.resolve()
    if racine == (local / "GTVGestion").resolve():
        raise SystemExit("Refusé : c'est le dossier réel de GTV Gestion. Indiquez une racine d'essai.")
    return racine


def preparer_env(racine: Path) -> None:
    os.environ["GTVGESTION_DATA_DIR"] = str(racine)
    os.environ["GTVGESTION_AUTO_SAUVEGARDE"] = "0"
    os.environ["GTVGESTION_PROTEGER_DOSSIER"] = "0"
    sys.path.insert(0, str(BACKEND))


def mot_de_passe_provisoire() -> str:
    # Lettres et chiffres garantis (règle : 8 caractères au moins, une lettre, un chiffre)
    return "Essai" + secrets.token_hex(4) + "7"


def charger_informatique_complement(db) -> list[str]:  # noqa: ANN001 (session SQLAlchemy)
    from sqlalchemy import func, select

    from app.informatique.models import Affectation, Agent, Equipement, Logiciel, TypeEquipement
    from app.informatique.schemas import EquipementCreate, InterventionCreate, LogicielIn, PretIn
    from app.informatique.services import affectations, equipements, interventions, logiciels

    if db.scalar(select(func.count()).select_from(Logiciel)):
        return ["Informatique : complément déjà présent"]
    types = {t.prefixe: t.id for t in db.scalars(select(TypeEquipement))}
    agents = [
        Agent(nom_complet="Didier Nzamba", matricule="GTV-0104", service="Technique", fonction="Ingénieur son"),
        Agent(nom_complet="Estelle Mouele", matricule="GTV-0105", service="Rédaction", fonction="Présentatrice"),
        Agent(nom_complet="Fabrice Ella", matricule="GTV-0106", service="Informatique", fonction="Technicien"),
    ]
    db.add_all(agents)
    db.commit()
    aujourd_hui = date.today()
    nouveaux = []
    for prefixe, marque, modele, serie, age in (
        ("POR", "HP", "EliteBook 840 G8", "HPEB840-G7", 500),
        ("POR", "Dell", "Latitude 5420", "DL5420-H8", 1400),
        ("ECR", "LG", "27UL500", "LG27-I9", 300),
        ("PER", "Logitech", "MK270 clavier et souris", "LGMK-J1", 100),
        ("SRV", "Synology", "DS920+", "SYN920-K2", 1000),
        ("TEL", "Yealink", "T46U", "YLT46-L3", 650),
    ):
        acquisition = aujourd_hui - timedelta(days=age)
        nouveaux.append(equipements.creer(db, EquipementCreate(
            type_id=types[prefixe], marque=marque, modele=modele, numero_serie=serie,
            date_acquisition=acquisition, fin_garantie=acquisition + timedelta(days=365 * 2 if age < 700 else 365),
            emplacement="Stock informatique",
        ), None))
    # Prêt en retard (retour prévu il y a 2 jours) et prêt en cours
    maintenant = datetime.now(timezone.utc)
    pret = affectations.preter(db, nouveaux[0].id, PretIn(
        agent_id=agents[1].id, date_retour_prevue=maintenant + timedelta(days=1), motif="Tournage extérieur Port-Gentil",
    ), None)
    # Le service refuse une date passée : on la recule ensuite pour simuler un retard (données d'essai).
    en_retard = db.get(Affectation, pret.id)
    en_retard.date_debut = maintenant - timedelta(days=6)
    en_retard.date_retour_prevue = maintenant - timedelta(days=2)
    db.commit()
    affectations.preter(db, nouveaux[1].id, PretIn(
        agent_id=agents[0].id, date_retour_prevue=maintenant + timedelta(days=5), motif="Mission régionale",
    ), None)
    interventions.creer(db, InterventionCreate(
        equipement_id=nouveaux[4].id, type="preventive", priorite="normale",
        description="Remplacement d'un disque du NAS signalé dégradé", demandeur="Fabrice Ella",
    ), None)

    lg = [
        logiciels.creer(db, LogicielIn(nom="Microsoft Office", editeur="Microsoft", version="2021",
                                       type_licence="perpetuelle", nb_licences=10,
                                       date_acquisition=aujourd_hui - timedelta(days=600), cout=1_500_000), None),
        logiciels.creer(db, LogicielIn(nom="Adobe Premiere Pro", editeur="Adobe", version="2026",
                                       type_licence="abonnement", nb_licences=3,
                                       date_acquisition=aujourd_hui - timedelta(days=330),
                                       date_expiration=aujourd_hui + timedelta(days=35), cout=900_000), None),
        logiciels.creer(db, LogicielIn(nom="ESET Endpoint Security", editeur="ESET", version="11",
                                       type_licence="abonnement", nb_licences=25,
                                       date_acquisition=aujourd_hui - timedelta(days=380),
                                       date_expiration=aujourd_hui - timedelta(days=15), cout=600_000), None),
    ]
    tous = list(db.scalars(select(Equipement).where(Equipement.etat != "reforme")))
    for eq in tous[:4]:
        logiciels.installer(db, lg[0].id, eq.id, None)
        logiciels.installer(db, lg[2].id, eq.id, None)
    logiciels.installer(db, lg[1].id, tous[2].id, None)
    return [f"Informatique : +3 agents, +{len(nouveaux)} équipements, 2 prêts (1 en retard), "
            "1 maintenance préventive, 3 logiciels (1 expire sous 35 jours, 1 expiré)"]


def creer_comptes(db, mdp: str) -> list[str]:  # noqa: ANN001
    from app.auth.schemas import CompteCreate, RolesSecteurs
    from app.auth.services import comptes

    lignes = []
    for nom, email, secteur, role in COMPTES:
        if comptes.par_email(db, email) is not None:
            continue
        roles = RolesSecteurs(magasin=role, informatique=role) if secteur is None else RolesSecteurs(**{secteur: role})
        comptes.creer(db, CompteCreate(nom_complet=nom, email=email, password=mdp, roles=roles), None)
        lignes.append(f"  {email:<26} {nom} ({role}{'' if secteur else ', les deux secteurs'})")
    db.commit()
    return lignes


def ecrire_lanceur(racine: Path) -> Path:
    exe = PROJET / "dist" / "GTVGestion.exe"
    lanceur = racine / "Lancer GTV Gestion (essai).bat"
    lanceur.write_bytes((
        "@echo off\r\n"
        "REM Lance GTV Gestion sur les données d'essai de ce dossier (jamais sur les données réelles).\r\n"
        "set GTVGESTION_DATA_DIR=%~dp0.\r\n"
        f'start "" "{exe}"\r\n'
    ).encode("cp1252"))
    return lanceur


def main() -> None:
    racine = racine_cible()
    preparer_env(racine)

    from fastapi.testclient import TestClient

    from app.bases.auth import AUTH
    from app.bases.informatique import INFORMATIQUE
    from app.bases.magasin import MAGASIN
    from app.informatique.seed import seed_demo as seed_info
    from app.magasin.seed import seed_demo as seed_magasin
    from app.main import create_app

    # Démarrage complet (création des bases, migrations, données initiales), puis arrêt propre
    with TestClient(create_app(), base_url="http://127.0.0.1") as client:
        assert client.get("/api/health").status_code == 200
        with MAGASIN.session() as db:
            seed_magasin(db)
        with INFORMATIQUE.session() as db:
            seed_info(db)
            resume = charger_informatique_complement(db)
        fichier_comptes = racine / "COMPTES_ESSAI.txt"
        mdp = mot_de_passe_provisoire()
        with AUTH.session() as db:
            lignes = creer_comptes(db, mdp)
        if lignes:
            fichier_comptes.write_bytes((
                "COMPTES D'ESSAI de GTV Gestion (données fictives, pas pour la production)\r\n\r\n"
                "Super Admin : à créer vous-même par l'assistant au premier lancement.\r\n\r\n"
                f"Comptes par rôle, mot de passe provisoire commun : {mdp}\r\n"
                "Il sera demandé de le changer à la première connexion.\r\n\r\n"
                + "\r\n".join(lignes) + "\r\n"
            ).encode("utf-8-sig"))

    lanceur = ecrire_lanceur(racine)
    print(f"Racine d'essai : {racine}")
    print("Magasin : 15 matériels, 10 emprunteurs, 3 mouvements (1 en cours, 1 en retard, 1 rendu)")
    print("Informatique : 3 agents, 6 équipements, 2 affectations, 1 panne")
    for ligne in resume:
        print(ligne)
    print(f"Comptes par rôle : {len(lignes)} créé(s), voir {fichier_comptes}" if lignes else "Comptes : déjà présents")
    print(f"Lanceur : {lanceur}")


if __name__ == "__main__":
    main()
