"""Dossiers des agents : liste, fiche, historique, sortie des effectifs, corbeille."""
from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import appliquer_tri, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.rh.models import Agent, Contrat, Document, Evenement, Poste, Service
from app.rh.schemas import AgentRhIn, AgentRhOut, AgentRhResume, AgentRhUpdate, EvenementOut, SortieAgentIn
from app.rh.services import reglages
from app.rh.services.journal import journaliser

logger = logging.getLogger(__name__)

LIBELLES_STATUT = {
    "fonctionnaire": "Fonctionnaire", "contractuel": "Contractuel", "pigiste": "Pigiste", "stagiaire": "Stagiaire",
    "a_preciser": "À préciser",
}


def date_retraite(naissance: date | None, age: int) -> date | None:
    if naissance is None:
        return None
    try:
        return naissance.replace(year=naissance.year + age)
    except ValueError:  # 29 février
        return naissance.replace(year=naissance.year + age, day=28)


def resume(a: Agent) -> AgentRhResume:
    return AgentRhResume(
        id=a.id, matricule=a.matricule, nom_complet=a.nom_complet, statut=a.statut,  # type: ignore[arg-type]
        poste_id=a.poste_id, poste_nom=a.poste.nom if a.poste else None,
        service_id=a.service_id, service_nom=a.service.nom if a.service else None,
        telephone=a.telephone, email=a.email, actif=a.actif, date_embauche=a.date_embauche, photo=a.photo,
    )


def vers_out(db: Session, a: Agent) -> AgentRhOut:
    def compter(modele: type[Contrat] | type[Document]) -> int:
        return db.scalar(select(func.count()).select_from(modele).where(
            modele.agent_id == a.id, modele.supprime_le.is_(None))) or 0

    return AgentRhOut(
        **resume(a).model_dump(), date_naissance=a.date_naissance, adresse=a.adresse,
        numero_cnss=a.numero_cnss, numero_cnamgs=a.numero_cnamgs, date_sortie=a.date_sortie,
        motif_sortie=a.motif_sortie,
        date_retraite=date_retraite(a.date_naissance, reglages.entier(db, "age_retraite")),
        nb_contrats=compter(Contrat), nb_documents=compter(Document),
    )


def get(db: Session, agent_id: int) -> Agent:
    a = db.get(Agent, agent_id)
    if a is None or a.supprime_le is not None:
        raise Introuvable("Agent introuvable.")
    return a


def services_diriges(db: Session, agent_id: int) -> list[str]:
    return list(db.scalars(select(Service.nom).where(Service.chef_agent_id == agent_id, Service.actif.is_(True))
                           .order_by(Service.nom)))


# ---------- Liste ----------
COLONNES_TRI = {
    "nom_complet": func.lower(Agent.nom_complet),
    "matricule": Agent.matricule,
    "statut": Agent.statut,
    "service": func.lower(Service.nom),
    "poste": func.lower(Poste.nom),
    "date_embauche": Agent.date_embauche,
}


def requete_liste(
    *, q: str | None = None, service_id: int | None = None, statut: str | None = None,
    poste_id: int | None = None, actif: bool | None = None, tri: str | None = None,
) -> Select[tuple[Agent]]:
    requete = (
        select(Agent)
        .outerjoin(Service, Service.id == Agent.service_id)
        .outerjoin(Poste, Poste.id == Agent.poste_id)
        .where(Agent.supprime_le.is_(None))
        .order_by(func.lower(Agent.nom_complet), Agent.id)
    )
    if service_id is not None:
        requete = requete.where(Agent.service_id == service_id)
    if statut:
        requete = requete.where(Agent.statut == statut)
    if poste_id is not None:
        requete = requete.where(Agent.poste_id == poste_id)
    if actif is not None:
        requete = requete.where(Agent.actif.is_(actif))
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Agent.nom_complet).like(motif), func.lower(Agent.matricule).like(motif),
            func.lower(Service.nom).like(motif), func.lower(Poste.nom).like(motif),
        ))
    return appliquer_tri(requete, tri, COLONNES_TRI)


def lister(db: Session, *, page: int = 1, page_size: int = 50, **filtres: object) -> tuple[list[AgentRhResume], int, int, int]:
    items, total, page, page_size = paginer(db, requete_liste(**filtres), page, page_size)  # type: ignore[arg-type]
    return [resume(a) for a in items], total, page, page_size


# ---------- Création et modification ----------
def _verifier_matricule(db: Session, matricule: str | None, exclure: int | None = None) -> None:
    if not matricule:
        return
    requete = select(Agent.id).where(func.upper(Agent.matricule) == matricule.upper())
    if exclure is not None:
        requete = requete.where(Agent.id != exclure)
    if db.scalar(requete) is not None:
        raise ErreurMetier("Ce matricule est déjà attribué à un autre dossier (vérifiez aussi la corbeille).")


def _verifier_references(db: Session, champs: dict[str, object]) -> None:
    if champs.get("service_id") is not None and db.get(Service, champs["service_id"]) is None:
        raise ErreurMetier("Service inconnu.")
    if champs.get("poste_id") is not None and db.get(Poste, champs["poste_id"]) is None:
        raise ErreurMetier("Poste inconnu.")


def _libelle(db: Session, champ: str, valeur: object) -> str | None:
    if valeur is None:
        return None
    if champ == "statut":
        return LIBELLES_STATUT.get(str(valeur), str(valeur))
    modele = Service if champ == "service_id" else Poste
    ligne = db.get(modele, valeur)
    return ligne.nom if ligne is not None else None


def _evenement(db: Session, a: Agent, type_: str, avant: str | None, apres: str | None,
               operateur: Operateur | None) -> None:
    db.add(Evenement(agent_id=a.id, type=type_, avant=avant, apres=apres,
                     auteur=operateur.nom_complet if operateur else None))


def creer(db: Session, data: AgentRhIn, operateur: Operateur | None) -> AgentRhOut:
    champs = data.model_dump()
    _verifier_matricule(db, data.matricule)
    _verifier_references(db, champs)
    a = Agent(**champs)
    db.add(a)
    db.flush()
    situation = " · ".join(v for v in (_libelle(db, c, champs[c]) for c in ("statut", "poste_id", "service_id")) if v)
    _evenement(db, a, "creation", None, situation, operateur)
    journaliser(db, operateur, "AGENT_CREE", "agent", a.id, {"nom": a.nom_complet, "situation": situation})
    db.commit()
    db.refresh(a)
    return vers_out(db, a)


CHAMPS_CARRIERE = {"statut": "statut", "poste_id": "poste", "service_id": "service"}


def modifier(db: Session, agent_id: int, data: AgentRhUpdate, operateur: Operateur | None) -> AgentRhOut:
    a = get(db, agent_id)
    champs = data.model_dump(exclude_unset=True)
    for cle in ("nom_complet", "statut"):
        if cle in champs and champs[cle] is None:
            del champs[cle]
    _verifier_matricule(db, champs.get("matricule"), exclure=a.id)
    _verifier_references(db, champs)
    avant = {k: getattr(a, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(a, cle, valeur)
    modifs = differences(avant, champs)
    for champ, nom in CHAMPS_CARRIERE.items():
        if champ not in modifs:
            continue
        ancien, nouveau = _libelle(db, champ, avant[champ]), _libelle(db, champ, champs[champ])
        _evenement(db, a, nom, ancien, nouveau, operateur)
        del modifs[champ]
        modifs[nom] = f"{ancien or '∅'} → {nouveau or '∅'}"
    if modifs:
        journaliser(db, operateur, "AGENT_MODIFIE", "agent", a.id, {"nom": a.nom_complet, **modifs})
    db.commit()
    db.refresh(a)
    return vers_out(db, a)


def _refuser_si_chef(db: Session, a: Agent) -> None:
    diriges = services_diriges(db, a.id)
    if diriges:
        raise ErreurMetier(f"{a.nom_complet} est chef de : {', '.join(diriges)}. Désignez d'abord un autre chef.")


def _desactiver_compte_lie(db_auth: Session, a: Agent, operateur: Operateur) -> None:
    """Un départ ou une mise à la corbeille ne doit pas laisser actif le compte applicatif relié,
    sinon la personne garde ses droits RH (mot de passe connu ou session ouverte) après son départ."""
    if a.compte_id is None:
        return
    from app.auth.schemas import CompteUpdate
    from app.auth.services import comptes as svc_comptes

    try:
        svc_comptes.modifier(db_auth, a.compte_id, CompteUpdate(actif=False), operateur)
    except ErreurMetier:
        logger.warning("Compte %s lié à l'agent %s non désactivé automatiquement.", a.compte_id, a.id)


def sortir(db_auth: Session, db: Session, agent_id: int, data: SortieAgentIn, operateur: Operateur) -> AgentRhOut:
    a = get(db, agent_id)
    if not a.actif:
        raise ErreurMetier("Cet agent est déjà sorti des effectifs.")
    _refuser_si_chef(db, a)
    a.actif = False
    a.date_sortie = data.date_sortie
    a.motif_sortie = data.motif
    _evenement(db, a, "sortie", None, f"{data.date_sortie:%d/%m/%Y} · {data.motif}", operateur)
    journaliser(db, operateur, "AGENT_SORTI", "agent", a.id,
                {"nom": a.nom_complet, "date": data.date_sortie, "motif": data.motif})
    db.commit()
    _desactiver_compte_lie(db_auth, a, operateur)
    return vers_out(db, a)


def reintegrer(db: Session, agent_id: int, operateur: Operateur) -> AgentRhOut:
    a = get(db, agent_id)
    if a.actif:
        raise ErreurMetier("Cet agent fait déjà partie des effectifs.")
    a.actif = True
    a.date_sortie = None
    a.motif_sortie = None
    _evenement(db, a, "reintegration", None, None, operateur)
    journaliser(db, operateur, "AGENT_REINTEGRE", "agent", a.id, {"nom": a.nom_complet})
    db.commit()
    return vers_out(db, a)


def mettre_a_la_corbeille(db_auth: Session, db: Session, agent_id: int, operateur: Operateur) -> None:
    a = get(db, agent_id)
    _refuser_si_chef(db, a)
    a.supprime_le = utcnow()
    a.supprime_par = operateur.nom_complet
    journaliser(db, operateur, "CORBEILLE_AJOUT", "agent", a.id, {"nom": a.nom_complet})
    db.commit()
    _desactiver_compte_lie(db_auth, a, operateur)


def historique(db: Session, agent_id: int) -> list[EvenementOut]:
    get(db, agent_id)
    requete = select(Evenement).where(Evenement.agent_id == agent_id).order_by(Evenement.date.desc(), Evenement.id.desc())
    return [EvenementOut(id=e.id, date=e.date, type=e.type, avant=e.avant, apres=e.apres, auteur=e.auteur)
            for e in db.scalars(requete)]
