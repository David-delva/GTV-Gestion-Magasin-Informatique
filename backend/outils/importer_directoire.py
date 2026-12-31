"""Importe un annuaire du personnel (services, fonctions, agents, photos) dans la base RH, et l'historique de la
direction s'il est fourni.

Usage (depuis backend) :
    .venv\\Scripts\\python.exe -I outils\\importer_directoire.py [racine]

Racine par défaut : %USERPROFILE%\\GTVGestion_reel. Le dossier de l'application installée
(%LOCALAPPDATA%\\GTVGestion) est refusé.

Données lues dans <racine>\\import\\ (elles ne sont pas dans le dépôt) :
    directoire.json : {"services": [{"nom", "chef"}], "agents": [{"nom_complet", "poste", "service", "photo"}]}
    photos\\         : les images citées par « photo » (vide : pas de photo)
    historique.json (facultatif), du plus ancien au plus récent :
        [{"nom", "fonction", "epoque", "periode", "annee_debut", "note", "en_fonction", "a_confirmer", "agent"}]
        « epoque » : "rtg" ou "gabon_television" ; « agent » : nom complet de sa fiche du personnel

Sur une base neuve, le premier compte (Super Admin) est créé à partir des variables d'environnement
GTV_ADMIN_EMAIL, GTV_ADMIN_MDP et GTV_ADMIN_NOM (facultative) ; le code de récupération est écrit dans
<racine>\\CODE_RECUPERATION.txt. Aucun identifiant n'est écrit dans ce fichier.

Le script peut être relancé : ce qui existe déjà (même nom, y compris à la corbeille) n'est ni recréé ni
écrasé. Les agents arrivent au statut « À préciser ».
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[1]


def racine_cible() -> Path:
    racine = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["USERPROFILE"]) / "GTVGestion_reel"
    racine = racine.resolve()
    if racine == (Path(os.environ["LOCALAPPDATA"]) / "GTVGestion").resolve():
        raise SystemExit("Refusé : c'est le dossier de l'application installée.")
    if not (racine / "import" / "directoire.json").is_file():
        raise SystemExit(f"Fichier absent : {racine / 'import' / 'directoire.json'}")
    return racine


def premier_compte(racine: Path) -> SimpleNamespace:
    """Super Admin auteur des créations ; créé sur une base neuve."""
    from sqlalchemy import select

    from app.auth.models import Compte
    from app.auth.schemas import InstallationIn
    from app.auth.services import installation
    from app.bases.registre import AUTH

    with AUTH.session() as db:
        if not installation.est_installe(db):
            email, mdp = os.environ.get("GTV_ADMIN_EMAIL"), os.environ.get("GTV_ADMIN_MDP")
            if not email or not mdp:
                raise SystemExit("Base neuve : définissez GTV_ADMIN_EMAIL et GTV_ADMIN_MDP.")
            nom = os.environ.get("GTV_ADMIN_NOM", "Administrateur RH")
            compte, code = installation.installer(db, InstallationIn(nom_complet=nom, email=email, password=mdp))
            (racine / "CODE_RECUPERATION.txt").write_text(
                f"GTV Gestion : code de récupération du compte {compte.email}\n\n{code}\n\n"
                "Conservez-le à part (papier), puis supprimez ce fichier.\n", encoding="utf-8")
            print("Compte Super Admin créé.")
        else:
            compte = db.scalars(select(Compte).where(Compte.super_admin.is_(True)).order_by(Compte.id)).first()
        return SimpleNamespace(id=compte.id, nom_complet=compte.nom_complet)


def importer(racine: Path, operateur: SimpleNamespace) -> None:
    from sqlalchemy import select

    from app.bases.registre import RH
    from app.rh.models import Agent, Poste, Service
    from app.rh.schemas import AgentRhIn, PosteIn, ServiceIn, ServiceUpdate
    from app.rh.services import agents, photos, reglages

    donnees = json.loads((racine / "import" / "directoire.json").read_text(encoding="utf-8"))
    dossier_photos = (racine / "import" / "photos").resolve()
    bilan = {"services": 0, "postes": 0, "agents": 0, "photos": 0, "chefs": 0}
    with RH.session() as db:
        services = {s.nom: s.id for s in db.scalars(select(Service))}
        for s in donnees["services"]:
            if s["nom"] not in services:
                services[s["nom"]] = reglages.creer_service(db, ServiceIn(nom=s["nom"]), operateur).id
                bilan["services"] += 1
        postes = {p.nom.lower(): p.id for p in db.scalars(select(Poste))}
        presents = {a.nom_complet: a.id for a in db.scalars(select(Agent))}
        for ligne in donnees["agents"]:
            nom, poste = ligne["nom_complet"], ligne["poste"]
            if poste.lower() not in postes:
                postes[poste.lower()] = reglages.creer_poste(db, PosteIn(nom=poste), operateur).id
                bilan["postes"] += 1
            if nom not in presents:
                fiche = AgentRhIn(nom_complet=nom, statut="a_preciser", service_id=services[ligne["service"]],
                                  poste_id=postes[poste.lower()])
                presents[nom] = agents.creer(db, fiche, operateur).id
                bilan["agents"] += 1
            agent = db.get(Agent, presents[nom])
            if ligne.get("photo") and agent.photo is None and agent.supprime_le is None:
                # Nom de fichier seul : jamais de chemin venu du fichier importé
                image = dossier_photos / Path(ligne["photo"]).name
                photos.enregistrer(db, agent.id, image.read_bytes(), operateur)
                bilan["photos"] += 1
        for s in donnees["services"]:
            service = db.get(Service, services[s["nom"]])
            if s.get("chef") and service.chef_agent_id is None:
                reglages.modifier_service(db, service.id, ServiceUpdate(chef_agent_id=presents[s["chef"]]), operateur)
                bilan["chefs"] += 1
    print("Ajoutés : " + ", ".join(f"{n} {cle}" for cle, n in bilan.items()))


def importer_historique(racine: Path, operateur: SimpleNamespace) -> None:
    from sqlalchemy import select

    from app.bases.registre import RH
    from app.rh.models import Agent, Dirigeant
    from app.rh.schemas import DirigeantIn
    from app.rh.services import direction

    fichier = racine / "import" / "historique.json"
    if not fichier.is_file():
        return
    ajoutes = 0
    with RH.session() as db:
        presents = set(db.scalars(select(Dirigeant.nom)))
        fiches = {a.nom_complet: a.id for a in db.scalars(select(Agent).where(Agent.supprime_le.is_(None)))}
        for ligne in json.loads(fichier.read_text(encoding="utf-8")):
            agent = ligne.pop("agent", None)
            if ligne["nom"] in presents:
                continue
            direction.creer(db, DirigeantIn(**ligne, agent_id=fiches[agent] if agent else None), operateur)
            ajoutes += 1
    print(f"Historique de la direction : {ajoutes} entrée(s) ajoutée(s).")


def main() -> None:
    racine = racine_cible()
    os.environ["GTVGESTION_DATA_DIR"] = str(racine)
    os.environ["GTVGESTION_AUTO_SAUVEGARDE"] = "0"
    sys.path.insert(0, str(BACKEND))
    from app.bases.registre import fermer_tout
    from app.main import demarrer_donnees

    demarrer_donnees()
    try:
        operateur = premier_compte(racine)
        importer(racine, operateur)
        importer_historique(racine, operateur)
    finally:
        fermer_tout()


if __name__ == "__main__":
    main()
