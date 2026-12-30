"""Importe un relevé du parc informatique (équipements et détenteurs) dans les bases Informatique et RH.

Usage (depuis backend) :
    .venv\\Scripts\\python.exe -I outils\\importer_parc.py [racine]

Racine par défaut : %USERPROFILE%\\GTVGestion_reel. Le dossier de l'application installée
(%LOCALAPPDATA%\\GTVGestion) est refusé.

Données lues dans <racine>\\import\\parc.json (elles ne sont pas dans le dépôt) :
    {"releve": "JJ/MM/AAAA",
     "personnes": [{"nom", "service"}],   # créées dans la RH et comme agents de l'Informatique
     "equipements": [{"n", "source", "type", "marque", "modele", "serie", "details", "wifi", "ethernet",
                      "mac": [], "personne", "service", "emplacement", "hors_service", "remarque",
                      "intervention"}]}
    « type » : préfixe d'un type d'équipement (PC, IMP…) ; « source » : ligne du relevé, recopiée dans les
    observations ; « intervention » : travail à faire, sans immobiliser l'équipement.

Chaque équipement est mis en service chez sa personne ou son service ; « hors_service » ouvre en plus une
panne qui l'immobilise. Le script peut être relancé : une ligne déjà importée (même relevé, même « n ») et
une personne déjà présente (même nom) ne sont ni recréées ni écrasées.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[1]


def racine_cible() -> Path:
    racine = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["USERPROFILE"]) / "GTVGestion_reel"
    racine = racine.resolve()
    if racine == (Path(os.environ["LOCALAPPDATA"]) / "GTVGestion").resolve():
        raise SystemExit("Refusé : c'est le dossier de l'application installée.")
    if not (racine / "import" / "parc.json").is_file():
        raise SystemExit(f"Fichier absent : {racine / 'import' / 'parc.json'}")
    return racine


def adresse_mac(saisie: str) -> str:
    """AA:BB:CC:DD:EE:FF ; une adresse incomplète reste telle quelle, signalée."""
    chiffres = re.sub(r"[^0-9A-Fa-f]", "", saisie).upper()
    if len(chiffres) != 12:
        return f"{saisie} (incomplète, à vérifier)"
    return ":".join(chiffres[i:i + 2] for i in range(0, 12, 2))


def configuration(ligne: dict) -> str | None:
    lignes = [ligne["details"]] if ligne.get("details") else []
    if ligne.get("wifi"):
        lignes.append(f"MAC Wi-Fi : {adresse_mac(ligne['wifi'])}")
    if ligne.get("ethernet"):
        lignes.append(f"MAC Ethernet : {adresse_mac(ligne['ethernet'])}")
    lignes += [f"MAC : {adresse_mac(a)}" for a in ligne.get("mac", [])]
    return "\n".join(lignes) or None


def importer_personnes(donnees: dict, operateur: SimpleNamespace, bilan: Counter) -> None:
    from sqlalchemy import select

    from app.bases.registre import RH
    from app.rh.models import Agent, Service
    from app.rh.schemas import AgentRhIn, ServiceIn
    from app.rh.services import agents, reglages

    with RH.session() as db:
        services = {s.nom.casefold(): s.id for s in db.scalars(select(Service))}
        presents = {a.nom_complet.casefold() for a in db.scalars(select(Agent))}
        for personne in donnees["personnes"]:
            if personne["nom"].casefold() in presents:
                continue
            service = personne.get("service")
            if service and service.casefold() not in services:
                services[service.casefold()] = reglages.creer_service(db, ServiceIn(nom=service), operateur).id
                bilan["services RH"] += 1
            fiche = AgentRhIn(nom_complet=personne["nom"], statut="a_preciser",
                              service_id=services[service.casefold()] if service else None)
            agents.creer(db, fiche, operateur)
            bilan["personnes RH"] += 1


def importer_parc(donnees: dict, operateur: SimpleNamespace, bilan: Counter) -> None:
    from sqlalchemy import select

    from app.bases.registre import INFORMATIQUE
    from app.informatique.models import Agent, Equipement, TypeEquipement
    from app.informatique.schemas import AffectationIn, AgentIn, EquipementCreate, InterventionCreate
    from app.informatique.services import affectations, agents, equipements, interventions

    motif = f"Relevé du parc du {donnees['releve']}"
    with INFORMATIQUE.session() as db:
        types = {t.prefixe: t.id for t in db.scalars(select(TypeEquipement))}
        detenteurs = {a.nom_complet.casefold(): a.id for a in db.scalars(select(Agent))}
        for personne in donnees["personnes"]:
            if personne["nom"].casefold() not in detenteurs:
                fiche = AgentIn(nom_complet=personne["nom"], service=personne.get("service"))
                detenteurs[personne["nom"].casefold()] = agents.creer(db, fiche, operateur).id
                bilan["agents Informatique"] += 1
        deja = [o for o in db.scalars(select(Equipement.observations)) if o]
        for ligne in donnees["equipements"]:
            repere = f"Relevé du {donnees['releve']}, n° {ligne['n']} :"
            if any(o.startswith(repere) for o in deja):
                continue
            observations = f"{repere} « {ligne['source']} »"
            if ligne.get("remarque"):
                observations += f"\n{ligne['remarque']}"
            e = equipements.creer(db, EquipementCreate(
                type_id=types[ligne["type"]], marque=ligne.get("marque"), modele=ligne.get("modele"),
                numero_serie=ligne.get("serie"), configuration=configuration(ligne), observations=observations,
            ), operateur)
            personne = ligne.get("personne")
            affectations.affecter(db, e.id, AffectationIn(
                agent_id=detenteurs[personne.casefold()] if personne else None, service=ligne.get("service"),
                emplacement=ligne.get("emplacement"), motif=motif), operateur)
            bilan["équipements"] += 1
            if ligne.get("hors_service"):
                interventions.creer(db, InterventionCreate(
                    equipement_id=e.id, type="panne", description=f"Hors service ({motif.lower()}).",
                    immobiliser=True), operateur)
                bilan["pannes"] += 1
            if ligne.get("intervention"):
                interventions.creer(db, InterventionCreate(
                    equipement_id=e.id, type="autre", description=ligne["intervention"], immobiliser=False), operateur)
                bilan["travaux à faire"] += 1


def main() -> None:
    racine = racine_cible()
    os.environ["GTVGESTION_DATA_DIR"] = str(racine)
    os.environ["GTVGESTION_AUTO_SAUVEGARDE"] = "0"
    sys.path.insert(0, str(BACKEND))
    from app.bases.registre import fermer_tout
    from app.main import demarrer_donnees
    from outils.importer_directoire import premier_compte

    donnees = json.loads((racine / "import" / "parc.json").read_text(encoding="utf-8"))
    bilan: Counter = Counter()
    demarrer_donnees()
    try:
        operateur = premier_compte(racine)
        importer_personnes(donnees, operateur, bilan)
        importer_parc(donnees, operateur, bilan)
    finally:
        fermer_tout()
    print("Ajoutés : " + (", ".join(f"{n} {cle}" for cle, n in bilan.items()) or "rien"))


if __name__ == "__main__":
    main()
