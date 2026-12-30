"""Réglages RH : services, postes, valeurs de l'application."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.rh.models import Agent, Poste, Reglage, Service
from app.rh.schemas import (
    PosteIn,
    PosteOut,
    PosteUpdate,
    ReglagesRh,
    ServiceIn,
    ServiceOut,
    ServiceUpdate,
)
from app.rh.services.journal import journaliser

# Valeurs de départ, à corriger selon le règlement de l'établissement
DEFAUTS: dict[str, int] = {"age_retraite": 60}


def entier(db: Session, cle: str) -> int:
    ligne = db.get(Reglage, cle)
    return int(ligne.valeur) if ligne is not None else DEFAUTS[cle]


def lire(db: Session) -> ReglagesRh:
    return ReglagesRh(age_retraite=entier(db, "age_retraite"))


def modifier(db: Session, data: ReglagesRh, operateur: Operateur) -> ReglagesRh:
    avant = lire(db).model_dump()
    apres = data.model_dump()
    for cle, valeur in apres.items():
        ligne = db.get(Reglage, cle)
        if ligne is None:
            db.add(Reglage(cle=cle, valeur=str(valeur)))
        else:
            ligne.valeur = str(valeur)
    modifs = differences(avant, apres)
    if modifs:
        journaliser(db, operateur, "REGLAGES_MODIFIES", "reglage", None, modifs)
    db.commit()
    return data


def _nb_agents(db: Session, colonne) -> dict[int, int]:  # type: ignore[no-untyped-def]
    requete = (
        select(colonne, func.count())
        .where(Agent.actif.is_(True), Agent.supprime_le.is_(None), colonne.is_not(None))
        .group_by(colonne)
    )
    return {cle: nombre for cle, nombre in db.execute(requete)}


def _verifier_nom(db: Session, modele: type[Service] | type[Poste], nom: str, exclure: int | None = None) -> None:
    requete = select(modele.id).where(func.lower(modele.nom) == nom.lower())
    if exclure is not None:
        requete = requete.where(modele.id != exclure)
    if db.scalar(requete) is not None:
        raise ErreurMetier(f"« {nom} » existe déjà.")


# ---------- Services ----------
def _verifier_chef(db: Session, agent_id: int | None) -> None:
    if agent_id is None:
        return
    chef = db.get(Agent, agent_id)
    if chef is None or chef.supprime_le is not None or not chef.actif:
        raise ErreurMetier("Le chef de service doit être un agent présent dans les effectifs.")


def _service_out(db: Session, s: Service, effectifs: dict[int, int]) -> ServiceOut:
    chef = db.get(Agent, s.chef_agent_id) if s.chef_agent_id is not None else None
    return ServiceOut(id=s.id, nom=s.nom, chef_agent_id=s.chef_agent_id,
                      chef_nom=chef.nom_complet if chef is not None else None, actif=s.actif,
                      nb_agents=effectifs.get(s.id, 0))


def lister_services(db: Session) -> list[ServiceOut]:
    effectifs = _nb_agents(db, Agent.service_id)
    return [_service_out(db, s, effectifs) for s in db.scalars(select(Service).order_by(func.lower(Service.nom)))]


def creer_service(db: Session, data: ServiceIn, operateur: Operateur) -> ServiceOut:
    _verifier_nom(db, Service, data.nom)
    _verifier_chef(db, data.chef_agent_id)
    s = Service(**data.model_dump())
    db.add(s)
    db.flush()
    journaliser(db, operateur, "SERVICE_CREE", "service", s.id, {"nom": s.nom})
    db.commit()
    return _service_out(db, s, _nb_agents(db, Agent.service_id))


def modifier_service(db: Session, service_id: int, data: ServiceUpdate, operateur: Operateur) -> ServiceOut:
    s = db.get(Service, service_id)
    if s is None:
        raise Introuvable("Service introuvable.")
    champs = data.model_dump(exclude_unset=True)
    for cle in ("nom", "actif"):
        if cle in champs and champs[cle] is None:
            del champs[cle]
    if "nom" in champs:
        _verifier_nom(db, Service, champs["nom"], exclure=s.id)
    if champs.get("chef_agent_id") != s.chef_agent_id:
        _verifier_chef(db, champs.get("chef_agent_id"))
    avant = {k: getattr(s, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(s, cle, valeur)
    modifs = differences(avant, champs)
    if "chef_agent_id" in modifs:
        noms = [db.get(Agent, i).nom_complet if i is not None and db.get(Agent, i) else "∅"
                for i in (avant["chef_agent_id"], champs["chef_agent_id"])]
        del modifs["chef_agent_id"]
        modifs["chef"] = f"{noms[0]} → {noms[1]}"
    if modifs:
        journaliser(db, operateur, "SERVICE_MODIFIE", "service", s.id, {"nom": s.nom, **modifs})
    db.commit()
    return _service_out(db, s, _nb_agents(db, Agent.service_id))


# ---------- Postes ----------
def _poste_out(p: Poste, effectifs: dict[int, int]) -> PosteOut:
    return PosteOut(id=p.id, nom=p.nom, actif=p.actif, nb_agents=effectifs.get(p.id, 0))


def lister_postes(db: Session) -> list[PosteOut]:
    effectifs = _nb_agents(db, Agent.poste_id)
    return [_poste_out(p, effectifs) for p in db.scalars(select(Poste).order_by(func.lower(Poste.nom)))]


def creer_poste(db: Session, data: PosteIn, operateur: Operateur) -> PosteOut:
    _verifier_nom(db, Poste, data.nom)
    p = Poste(**data.model_dump())
    db.add(p)
    db.flush()
    journaliser(db, operateur, "POSTE_CREE", "poste", p.id, {"nom": p.nom})
    db.commit()
    return _poste_out(p, {})


def modifier_poste(db: Session, poste_id: int, data: PosteUpdate, operateur: Operateur) -> PosteOut:
    p = db.get(Poste, poste_id)
    if p is None:
        raise Introuvable("Poste introuvable.")
    champs = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if "nom" in champs:
        _verifier_nom(db, Poste, champs["nom"], exclure=p.id)
    avant = {k: getattr(p, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(p, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "POSTE_MODIFIE", "poste", p.id, {"nom": p.nom, **modifs})
    db.commit()
    return _poste_out(p, _nb_agents(db, Agent.poste_id))
