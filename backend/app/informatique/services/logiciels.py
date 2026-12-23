"""Logiciels, licences et installations sur les équipements."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.commun import aujourd_hui_local, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.informatique.models import Equipement, InstallationLogiciel, Logiciel
from app.informatique.schemas import InstallationOut, LogicielIn, LogicielOut, LogicielUpdate
from app.informatique.services import equipements
from app.informatique.services.journal import journaliser
from app.core.commun import appliquer_tri

ECHEANCE_JOURS = 90


def _nb_installations(db: Session, logiciel_id: int) -> int:
    """Licences consommées : un équipement réformé ne consomme plus de licence."""
    return db.scalar(select(func.count()).select_from(InstallationLogiciel)
                     .join(Equipement, Equipement.id == InstallationLogiciel.equipement_id)
                     .where(InstallationLogiciel.logiciel_id == logiciel_id, Equipement.etat != "reforme")) or 0


def vers_out(db: Session, lg: Logiciel) -> LogicielOut:
    aujourd_hui = aujourd_hui_local()
    nb = _nb_installations(db, lg.id)
    expire = lg.date_expiration is not None and lg.date_expiration < aujourd_hui
    return LogicielOut(
        id=lg.id, nom=lg.nom, editeur=lg.editeur, version=lg.version, type_licence=lg.type_licence,  # type: ignore[arg-type]
        reference_licence=lg.reference_licence, nb_licences=lg.nb_licences, nb_installations=nb,
        depassement=lg.nb_licences is not None and nb > lg.nb_licences,
        date_acquisition=lg.date_acquisition, date_expiration=lg.date_expiration,
        expire_bientot=(lg.date_expiration is not None and not expire
                        and lg.date_expiration <= aujourd_hui + timedelta(days=ECHEANCE_JOURS)),
        expire=expire, fournisseur=lg.fournisseur, cout=lg.cout, observations=lg.observations, actif=lg.actif,
    )


def get(db: Session, logiciel_id: int) -> Logiciel:
    lg = db.get(Logiciel, logiciel_id)
    if lg is None:
        raise Introuvable("Logiciel introuvable.")
    return lg


COLONNES_TRI = {
    "nom": func.lower(Logiciel.nom),
    "editeur": func.lower(Logiciel.editeur),
    "version": Logiciel.version,
    "type_licence": Logiciel.type_licence,
    "nb_licences": Logiciel.nb_licences,
    "date_expiration": Logiciel.date_expiration,
    "cout": Logiciel.cout,
}


def lister(
    db: Session, *, q: str | None = None, actif: bool | None = None, a_echeance: bool | None = None,
    tri: str | None = None, page: int = 1, page_size: int = 50,
) -> tuple[list[LogicielOut], int, int, int]:
    requete = select(Logiciel)
    if actif is not None:
        requete = requete.where(Logiciel.actif == actif)
    if a_echeance:
        requete = requete.where(Logiciel.date_expiration.is_not(None),
                                Logiciel.date_expiration <= aujourd_hui_local() + timedelta(days=ECHEANCE_JOURS))
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(func.lower(Logiciel.nom).like(motif), func.lower(Logiciel.editeur).like(motif),
                                    func.lower(Logiciel.reference_licence).like(motif)))
    items, total, page, page_size = paginer(
        db, appliquer_tri(requete.order_by(Logiciel.nom, Logiciel.id), tri, COLONNES_TRI), page, page_size)
    return [vers_out(db, lg) for lg in items], total, page, page_size


def _dates(date_acquisition: object, date_expiration: object) -> None:
    if date_acquisition and date_expiration and date_expiration < date_acquisition:  # type: ignore[operator]
        raise ErreurMetier("La date d'expiration doit suivre la date d'acquisition.")


def creer(db: Session, data: LogicielIn, operateur: Operateur | None) -> LogicielOut:
    _dates(data.date_acquisition, data.date_expiration)
    lg = Logiciel(**data.model_dump())
    db.add(lg)
    db.flush()
    journaliser(db, operateur, "LOGICIEL_CREE", "logiciel", lg.id, {"nom": lg.nom, "version": lg.version})
    db.commit()
    return vers_out(db, lg)


def modifier(db: Session, logiciel_id: int, data: LogicielUpdate, operateur: Operateur | None) -> LogicielOut:
    lg = get(db, logiciel_id)
    champs = data.model_dump(exclude_unset=True)
    if "nom" in champs and not champs["nom"]:
        raise ErreurMetier("Le nom est obligatoire.")
    if "type_licence" in champs and champs["type_licence"] is None:
        champs.pop("type_licence")
    _dates(champs.get("date_acquisition", lg.date_acquisition), champs.get("date_expiration", lg.date_expiration))
    avant = {k: getattr(lg, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(lg, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "LOGICIEL_MODIFIE", "logiciel", lg.id, {"nom": lg.nom, **modifs})
    db.commit()
    return vers_out(db, lg)


def _installation_out(i: InstallationLogiciel) -> InstallationOut:
    return InstallationOut(
        id=i.id, logiciel_id=i.logiciel_id, logiciel_nom=i.logiciel.nom, logiciel_version=i.logiciel.version,
        equipement_id=i.equipement_id, equipement_identifiant=i.equipement.identifiant,
        date_installation=i.date_installation, installe_par=i.installe_par,
    )


def installations(db: Session, *, logiciel_id: int | None = None, equipement_id: int | None = None) -> list[InstallationOut]:
    requete = select(InstallationLogiciel)
    if logiciel_id is not None:
        get(db, logiciel_id)
        requete = requete.where(InstallationLogiciel.logiciel_id == logiciel_id)
    if equipement_id is not None:
        equipements.get(db, equipement_id)
        requete = requete.where(InstallationLogiciel.equipement_id == equipement_id)
    return [_installation_out(i) for i in db.scalars(requete.order_by(InstallationLogiciel.date_installation.desc()))]


def installer(db: Session, logiciel_id: int, equipement_id: int, operateur: Operateur | None) -> InstallationOut:
    lg = get(db, logiciel_id)
    e = equipements.get(db, equipement_id)
    if not lg.actif:
        raise ErreurMetier("Ce logiciel est désactivé.")
    if e.etat == "reforme":
        raise ErreurMetier("Cet équipement est réformé.")
    i = InstallationLogiciel(logiciel_id=lg.id, equipement_id=e.id,
                             installe_par=operateur.nom_complet if operateur else None)
    db.add(i)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ErreurMetier(f"{lg.nom} est déjà enregistré sur {e.identifiant}.") from exc
    journaliser(db, operateur, "LOGICIEL_INSTALLE", "logiciel", lg.id, {"nom": lg.nom, "equipement": e.identifiant})
    db.commit()
    db.refresh(i)
    return _installation_out(i)


def desinstaller(db: Session, logiciel_id: int, equipement_id: int, operateur: Operateur | None) -> None:
    i = db.scalar(select(InstallationLogiciel).where(InstallationLogiciel.logiciel_id == logiciel_id,
                                                     InstallationLogiciel.equipement_id == equipement_id))
    if i is None:
        raise Introuvable("Installation introuvable.")
    journaliser(db, operateur, "LOGICIEL_DESINSTALLE", "logiciel", logiciel_id,
                {"nom": i.logiciel.nom, "equipement": i.equipement.identifiant})
    db.delete(i)
    db.commit()
