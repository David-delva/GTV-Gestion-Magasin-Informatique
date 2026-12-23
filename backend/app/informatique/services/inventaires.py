"""Inventaire du parc par scan : présents, manquants, emplacements différents, doublons.

Une seule session ouverte à la fois. Un équipement en prêt n'est pas compté comme manquant (absence
attendue). À la clôture, les emplacements constatés peuvent mettre à jour les fiches.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.core.commun import fuseau_local
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur
from app.informatique.models import Equipement, Pointage, SessionInventaire
from app.informatique.schemas import (
    InventaireDetail,
    InventaireIn,
    InventaireOut,
    PointageOut,
    ScanIn,
    ScanOut,
)
from app.informatique.services import equipements
from app.informatique.services.journal import journaliser

REMARQUE_PRET = "En prêt lors de l'inventaire"


def _differe(p: Pointage) -> bool:
    return (p.present and p.emplacement_constate is not None
            and (p.emplacement_attendu or "").strip().lower() != p.emplacement_constate.strip().lower())


def _pointage_out(p: Pointage) -> PointageOut:
    e = p.equipement
    return PointageOut(
        equipement_id=e.id, identifiant=e.identifiant, designation=equipements.designation(e),
        etat=e.etat, present=p.present, date=p.date, emplacement_attendu=p.emplacement_attendu,  # type: ignore[arg-type]
        emplacement_constate=p.emplacement_constate, emplacement_different=_differe(p), nb_scans=p.nb_scans,
        observateur=p.observateur,
    )


def _pointages(db: Session, s: SessionInventaire) -> list[Pointage]:
    return list(db.scalars(select(Pointage).where(Pointage.session_id == s.id).order_by(Pointage.date.desc())))


def _out(db: Session, s: SessionInventaire, pointages: list[Pointage] | None = None) -> InventaireOut:
    pointages = _pointages(db, s) if pointages is None else pointages
    presents = [p for p in pointages if p.present]
    manquants = [p for p in pointages if not p.present and p.remarque != REMARQUE_PRET]
    if s.statut == "ouvert":
        # Calcul en direct : le parc a pu changer depuis le début (prêt, réforme, création) et un équipement
        # en prêt pointé ne doit pas réduire le nombre de manquants.
        nb_manquants = db.scalar(select(func.count()).select_from(Equipement).where(
            Equipement.etat.not_in(("reforme", "en_pret")),
            Equipement.id.not_in(select(Pointage.equipement_id).where(Pointage.session_id == s.id)))) or 0
    else:
        nb_manquants = len(manquants)
    return InventaireOut(
        id=s.id, reference=s.reference, statut=s.statut, debut=s.debut, fin=s.fin,  # type: ignore[arg-type]
        ouvert_par=s.ouvert_par, cloture_par=s.cloture_par, remarque=s.remarque, nb_attendus=s.nb_attendus,
        nb_presents=len(presents), nb_manquants=nb_manquants,
        nb_emplacements_differents=sum(1 for p in presents if _differe(p)),
        nb_doublons=sum(1 for p in presents if p.nb_scans > 1),
    )


def _session(db: Session, reference: str) -> SessionInventaire:
    s = db.scalar(select(SessionInventaire).where(SessionInventaire.reference == reference))
    if s is None:
        raise Introuvable("Inventaire introuvable.")
    return s


def session_ouverte(db: Session) -> SessionInventaire | None:
    return db.scalar(select(SessionInventaire).where(SessionInventaire.statut == "ouvert").limit(1))


def lister(db: Session) -> list[InventaireOut]:
    return [_out(db, s) for s in db.scalars(select(SessionInventaire).order_by(SessionInventaire.debut.desc()))]


def detail(db: Session, reference: str) -> InventaireDetail:
    s = _session(db, reference)
    pointages = _pointages(db, s)
    resume = _out(db, s, pointages)
    if s.statut == "ouvert":
        pointes = {p.equipement_id for p in pointages}
        attendus = db.scalars(select(Equipement).where(Equipement.etat.not_in(("reforme", "en_pret")))
                              .order_by(Equipement.identifiant))
        manquants = [PointageOut(
            equipement_id=e.id, identifiant=e.identifiant, designation=equipements.designation(e),
            etat=e.etat, present=False, date=s.debut, emplacement_attendu=e.emplacement,  # type: ignore[arg-type]
            emplacement_constate=None, emplacement_different=False, nb_scans=0, observateur=None,
        ) for e in attendus if e.id not in pointes]
    else:
        manquants = [_pointage_out(p) for p in pointages if not p.present and p.remarque != REMARQUE_PRET]
    return InventaireDetail(**resume.model_dump(), pointages=[_pointage_out(p) for p in pointages if p.present],
                            manquants=manquants)


def demarrer(db: Session, data: InventaireIn, operateur: Operateur | None) -> InventaireOut:
    ouverte = session_ouverte(db)
    if ouverte is not None:
        raise ErreurMetier(f"L'inventaire {ouverte.reference} est encore en cours : clôturez-le d'abord.")
    base = f"INV-IT-{datetime.now(fuseau_local()):%Y%m%d-%H%M}"
    reference, n = base, 2
    while db.scalar(select(SessionInventaire.id).where(SessionInventaire.reference == reference)):
        reference, n = f"{base}-{n}", n + 1
    nb = db.scalar(select(func.count()).select_from(Equipement).where(Equipement.etat.not_in(("reforme", "en_pret"))))
    s = SessionInventaire(reference=reference, remarque=data.remarque, nb_attendus=nb or 0,
                          ouvert_par=operateur.nom_complet if operateur else None)
    db.add(s)
    db.flush()
    journaliser(db, operateur, "INVENTAIRE_DEBUT", "inventaire", reference, {"nb_attendus": s.nb_attendus})
    db.commit()
    return _out(db, s)


def _verifier_ouverte(s: SessionInventaire) -> None:
    if s.statut != "ouvert":
        raise ErreurMetier(f"L'inventaire {s.reference} est clôturé.")


def scanner(db: Session, reference: str, data: ScanIn, operateur: Operateur | None) -> ScanOut:
    s = _session(db, reference)
    _verifier_ouverte(s)
    e = equipements.par_code(db, data.code)
    if e.etat == "reforme":
        raise ErreurMetier(f"{e.identifiant} est réformé : il ne devrait plus être dans le parc.")
    p = db.scalar(select(Pointage).where(Pointage.session_id == s.id, Pointage.equipement_id == e.id))
    doublon = p is not None
    if p is None:
        p = Pointage(session_id=s.id, equipement_id=e.id, present=True, emplacement_attendu=e.emplacement,
                     emplacement_constate=data.emplacement_constate or e.emplacement, remarque=data.remarque,
                     observateur=operateur.nom_complet if operateur else None)
        db.add(p)
    else:
        p.nb_scans += 1
        p.date = utcnow()
        if data.emplacement_constate:
            p.emplacement_constate = data.emplacement_constate
    db.commit()
    db.refresh(p)
    sortie = _pointage_out(p)
    if doublon:
        message = f"{e.identifiant} déjà pointé ({p.nb_scans} scans) : doublon signalé."
    elif e.etat == "en_pret":
        message = f"{e.identifiant} pointé — attention : il est enregistré comme en prêt."
    elif sortie.emplacement_different:
        message = f"{e.identifiant} pointé, emplacement différent de la fiche ({e.emplacement or 'non renseigné'})."
    else:
        message = f"{e.identifiant} pointé."
    return ScanOut(pointage=sortie, doublon=doublon, message=message)


def annuler_pointage(db: Session, reference: str, equipement_id: int, operateur: Operateur | None) -> None:
    s = _session(db, reference)
    _verifier_ouverte(s)
    p = db.scalar(select(Pointage).where(Pointage.session_id == s.id, Pointage.equipement_id == equipement_id))
    if p is None:
        raise Introuvable("Pointage introuvable.")
    journaliser(db, operateur, "INVENTAIRE_ANNULATION", "inventaire", reference,
                {"identifiant": p.equipement.identifiant})
    db.delete(p)
    db.commit()


def cloturer(db: Session, reference: str, mettre_a_jour_emplacements: bool,
             operateur: Operateur | None) -> InventaireDetail:
    s = _session(db, reference)
    _verifier_ouverte(s)
    pointes = set(db.scalars(select(Pointage.equipement_id).where(Pointage.session_id == s.id)))
    for e in db.scalars(select(Equipement).where(Equipement.etat != "reforme")):
        if e.id not in pointes:
            db.add(Pointage(session_id=s.id, equipement_id=e.id, present=False, emplacement_attendu=e.emplacement,
                            nb_scans=0, remarque=REMARQUE_PRET if e.etat == "en_pret" else None))
    corriges = 0
    if mettre_a_jour_emplacements:
        for p in db.scalars(select(Pointage).where(Pointage.session_id == s.id, Pointage.present.is_(True))):
            if _differe(p):
                p.equipement.emplacement = p.emplacement_constate
                corriges += 1
    s.statut = "cloture"
    s.fin = utcnow()
    s.cloture_par = operateur.nom_complet if operateur else None
    db.flush()
    resume = _out(db, s)
    journaliser(db, operateur, "INVENTAIRE_CLOTURE", "inventaire", reference, {
        "presents": resume.nb_presents, "manquants": resume.nb_manquants,
        "emplacements_differents": resume.nb_emplacements_differents, "doublons": resume.nb_doublons,
        "emplacements_corriges": corriges})
    db.commit()
    return detail(db, reference)
