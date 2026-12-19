"""Base Informatique : données initiales (types d'équipement) et jeu de démonstration."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.informatique.models import TypeEquipement

# Types standard et préfixes de leurs séries d'identifiants (GTV-IT-<PRÉFIXE>-001)
TYPES_DEFAUT: tuple[tuple[str, str], ...] = (
    ("Ordinateur de bureau", "PC"),
    ("Ordinateur portable", "POR"),
    ("Écran", "ECR"),
    ("Imprimante et scanner", "IMP"),
    ("Serveur et stockage", "SRV"),
    ("Équipement réseau", "RES"),
    ("Périphérique", "PER"),
    ("Téléphonie", "TEL"),
    ("Accessoire", "ACC"),
)


def seed_minimal(db: Session) -> None:
    """Crée les types standard si la base n'en contient aucun (premier lancement)."""
    if db.scalar(select(func.count()).select_from(TypeEquipement)):
        return
    for nom, prefixe in TYPES_DEFAUT:
        db.add(TypeEquipement(nom=nom, prefixe=prefixe))
    db.commit()


def seed_demo(db: Session) -> None:
    """Jeu de démonstration (mode développement) : agents, équipements, une affectation, une panne."""
    from app.informatique.models import Agent, Equipement
    from app.informatique.services import affectations, equipements, interventions
    from app.informatique.schemas import AffectationIn, EquipementCreate, InterventionCreate

    if db.scalar(select(func.count()).select_from(Equipement)):
        return
    types = {t.prefixe: t.id for t in db.scalars(select(TypeEquipement))}
    agents = [
        Agent(nom_complet="Aline Mba", matricule="GTV-0101", service="Rédaction", fonction="Journaliste"),
        Agent(nom_complet="Brice Ndong", matricule="GTV-0102", service="Production", fonction="Monteur"),
        Agent(nom_complet="Carine Obame", matricule="GTV-0103", service="Direction", fonction="Assistante"),
    ]
    db.add_all(agents)
    db.commit()
    aujourd_hui = date.today()
    creations = [
        ("PC", "Dell", "OptiPlex 7090", "DL7090-A1", aujourd_hui - timedelta(days=365 * 6)),
        ("PC", "HP", "ProDesk 600", "HP600-B2", aujourd_hui - timedelta(days=365 * 2)),
        ("POR", "Lenovo", "ThinkPad T14", "LNT14-C3", aujourd_hui - timedelta(days=200)),
        ("ECR", "Samsung", "S24R350", "SMS24-D4", aujourd_hui - timedelta(days=400)),
        ("IMP", "Canon", "i-SENSYS MF445", "CNMF-E5", aujourd_hui - timedelta(days=900)),
        ("RES", "Cisco", "Catalyst 2960", "CS2960-F6", aujourd_hui - timedelta(days=365 * 7)),
    ]
    crees = []
    for prefixe, marque, modele, serie, acquisition in creations:
        crees.append(equipements.creer(db, EquipementCreate(
            type_id=types[prefixe], marque=marque, modele=modele, numero_serie=serie,
            date_acquisition=acquisition, fin_garantie=acquisition + timedelta(days=365 * 3),
            emplacement="Stock informatique",
        ), None))
    affectations.affecter(db, crees[0].id, AffectationIn(agent_id=agents[0].id, service="Rédaction",
                                                        emplacement="Bureau 12"), None)
    affectations.affecter(db, crees[2].id, AffectationIn(agent_id=agents[1].id, service="Production",
                                                        emplacement="Salle de montage"), None)
    interventions.creer(db, InterventionCreate(equipement_id=crees[4].id, type="panne", priorite="haute",
                                               description="Bourrage papier répété", demandeur="Carine Obame"), None)
