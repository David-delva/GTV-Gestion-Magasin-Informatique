"""Comptes RH : l'administrateur RH gère les comptes réservés à la RH (Gestionnaire, Chef de service).

Un compte Super Admin, administrateur RH ou ayant un rôle dans un autre secteur reste du ressort du
Super Admin. La création et la modification passent par les services de la base Auth (mêmes règles,
même journal de sécurité).
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Compte
from app.auth.schemas import CompteCreate, CompteUpdate, RolesSecteurs
from app.auth.services import comptes as svc_comptes
from app.core.deps import CompteCourant
from app.core.errors import ErreurMetier
from app.rh.models import Agent
from app.rh.schemas import CompteRhIn, CompteRhOut, CompteRhUpdate
from app.rh.services import agents as svc_agents
from app.rh.services.journal import journaliser

ROLES_GERABLES = ("gestionnaire_rh", "chef_service")
MESSAGE_HORS_PERIMETRE = "Ce compte n'est pas réservé à la RH : adressez-vous au Super Admin."


def gerable(c: Compte, operateur_id: int) -> bool:
    roles = svc_comptes.roles_de(c)
    return not c.super_admin and set(roles) == {"rh"} and roles["rh"] in ROLES_GERABLES and c.id != operateur_id


def _vers_out(db: Session, c: Compte, operateur: CompteCourant) -> CompteRhOut:
    agent = db.scalar(select(Agent).where(Agent.compte_id == c.id))
    services = svc_agents.services_diriges(db, agent.id) if agent is not None else []
    return CompteRhOut(
        id=c.id, email=c.email, nom_complet=c.nom_complet, actif=c.actif, role=svc_comptes.roles_de(c).get("rh"),
        super_admin=c.super_admin, gerable=gerable(c, operateur.id),
        agent_id=agent.id if agent else None, agent_nom=agent.nom_complet if agent else None,
        services=services, derniere_connexion=c.derniere_connexion,
    )


def lister(db_auth: Session, db: Session, operateur: CompteCourant) -> list[CompteRhOut]:
    comptes = db_auth.scalars(select(Compte).order_by(func.lower(Compte.nom_complet), Compte.id)).unique()
    return [_vers_out(db, c, operateur) for c in comptes if c.super_admin or "rh" in svc_comptes.roles_de(c)]


def _verifier_agent_libre(db: Session, agent_id: int, compte_id: int | None) -> Agent:
    a = svc_agents.get(db, agent_id)
    if a.compte_id is not None and a.compte_id != compte_id:
        raise ErreurMetier(f"{a.nom_complet} est déjà relié à un autre compte.")
    return a


def creer(db_auth: Session, db: Session, data: CompteRhIn, operateur: CompteCourant) -> CompteRhOut:
    agent = _verifier_agent_libre(db, data.agent_id, None) if data.agent_id is not None else None
    c = svc_comptes.creer(db_auth, CompteCreate(
        nom_complet=data.nom_complet, email=data.email, password=data.mot_de_passe,
        roles=RolesSecteurs(rh=data.role),
    ), operateur)
    if agent is not None:
        agent.compte_id = c.id
    journaliser(db, operateur, "COMPTE_RH_CREE", "compte", c.id,
                {"nom": c.nom_complet, "role": data.role, "agent": agent.nom_complet if agent else None})
    db.commit()
    return _vers_out(db, c, operateur)


def _compte_gerable(db_auth: Session, compte_id: int, operateur: CompteCourant) -> Compte:
    c = svc_comptes.get(db_auth, compte_id)
    if not gerable(c, operateur.id):
        raise ErreurMetier(MESSAGE_HORS_PERIMETRE, 403)
    return c


def modifier(db_auth: Session, db: Session, compte_id: int, data: CompteRhUpdate,
             operateur: CompteCourant) -> CompteRhOut:
    _compte_gerable(db_auth, compte_id, operateur)
    champs = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    role = champs.pop("role", None)
    if role is not None:
        champs["roles"] = RolesSecteurs(rh=role)
    svc_comptes.modifier(db_auth, compte_id, CompteUpdate(**champs), operateur)
    c = svc_comptes.get(db_auth, compte_id)
    journaliser(db, operateur, "COMPTE_RH_MODIFIE", "compte", c.id,
                {"nom": c.nom_complet, **data.model_dump(exclude_unset=True, exclude_none=True)})
    db.commit()
    return _vers_out(db, c, operateur)


def mot_de_passe(db_auth: Session, db: Session, compte_id: int, nouveau: str, operateur: CompteCourant) -> None:
    c = _compte_gerable(db_auth, compte_id, operateur)
    svc_comptes.mot_de_passe_provisoire(db_auth, compte_id, nouveau, operateur)
    journaliser(db, operateur, "COMPTE_RH_MDP", "compte", c.id, {"nom": c.nom_complet})
    db.commit()


def lier(db_auth: Session, db: Session, compte_id: int, agent_id: int | None,
         operateur: CompteCourant) -> CompteRhOut:
    """Relie un compte à un dossier d'agent (périmètre du chef, interdiction de valider pour soi)."""
    c = svc_comptes.get(db_auth, compte_id)
    if not operateur.super_admin and not gerable(c, operateur.id):
        raise ErreurMetier(MESSAGE_HORS_PERIMETRE, 403)
    if not c.super_admin and "rh" not in svc_comptes.roles_de(c):
        raise ErreurMetier("Ce compte n'a aucun rôle RH.")
    nouveau = _verifier_agent_libre(db, agent_id, c.id) if agent_id is not None else None
    ancien = db.scalar(select(Agent).where(Agent.compte_id == c.id))
    if ancien is not None and (nouveau is None or ancien.id != nouveau.id):
        ancien.compte_id = None
        journaliser(db, operateur, "COMPTE_RH_DELIE", "compte", c.id,
                    {"nom": c.nom_complet, "agent": ancien.nom_complet})
        db.flush()  # libère l'unicité avant d'attribuer le compte à un autre dossier
    if nouveau is not None and nouveau.compte_id != c.id:
        nouveau.compte_id = c.id
        journaliser(db, operateur, "COMPTE_RH_LIE", "compte", c.id,
                    {"nom": c.nom_complet, "agent": nouveau.nom_complet})
    db.commit()
    return _vers_out(db, c, operateur)
