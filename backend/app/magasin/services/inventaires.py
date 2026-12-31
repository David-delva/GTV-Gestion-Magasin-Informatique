"""Inventaire physique par scan (table `inventaires`).

Une session d'inventaire est identifiée par `reference_session` (INV-AAAAMMJJ-HHMM). Son début et sa
clôture sont tracés dans le journal d'audit (pas de table supplémentaire). Pendant la session, chaque
scan crée une ligne `present=True` ; à la clôture, une ligne `present=False` est créée pour chaque
matériel non pointé. Un matériel en prêt n'est pas compté comme manquant (absence attendue).
La clôture fige aussi l'état de chaque fiche (`etat_attendu`) et les compteurs (journal) : une réparation ou
un prêt enregistré ensuite ne change pas le résultat affiché.
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.journal import Operateur
from app.core.errors import ErreurMetier, Introuvable
from app.bases import utcnow
from app.magasin.models import Inventaire, Journal, Materiel
from app.magasin.schemas import InventaireDetail, InventaireResume, LigneInventaire, ScanInventaireIn, ScanInventaireOut
from app.core.commun import fuseau_local
from app.magasin.services.journal import journaliser

MARQUE_PRET = "En prêt lors de l'inventaire"
ETATS_DEGRADES = ("endommage", "panne")
COMPTEURS = ("nb_attendus", "nb_presents", "nb_en_pret", "nb_manquants", "nb_ecarts")


# ---------- Sessions (début / clôture lus dans le journal) ----------
def _debut(db: Session, ref: str) -> Journal | None:
    return db.scalar(
        select(Journal).where(Journal.action == "INVENTAIRE_DEBUT", Journal.entite_id == ref).limit(1)
    )


def _cloture(db: Session, ref: str) -> Journal | None:
    return db.scalar(
        select(Journal).where(Journal.action == "INVENTAIRE_CLOTURE", Journal.entite_id == ref).limit(1)
    )


def _session(db: Session, ref: str) -> tuple[Journal, Journal | None]:
    debut = _debut(db, ref)
    if debut is None:
        raise Introuvable("Inventaire introuvable.")
    return debut, _cloture(db, ref)


def session_ouverte(db: Session) -> str | None:
    debuts = db.scalars(
        select(Journal.entite_id).where(Journal.action == "INVENTAIRE_DEBUT").order_by(Journal.date.desc())
    ).all()
    for ref in debuts:
        if ref and _cloture(db, ref) is None:
            return ref
    return None


def _nouvelle_reference(db: Session) -> str:
    base = f"INV-{datetime.now(fuseau_local()):%Y%m%d-%H%M}"
    ref, n = base, 2
    while _debut(db, ref) is not None:
        ref = f"{base}-{n}"
        n += 1
    return ref


def demarrer(db: Session, operateur: Operateur, remarque: str | None = None) -> InventaireResume:
    ouverte = session_ouverte(db)
    if ouverte:
        raise ErreurMetier(f"L'inventaire {ouverte} est encore en cours : clôturez-le avant d'en démarrer un autre.")
    ref = _nouvelle_reference(db)
    nb = db.scalar(select(func.count(Materiel.id))) or 0
    details: dict[str, object] = {"nb_materiels": nb}
    if remarque and remarque.strip():
        details["remarque"] = remarque.strip()
    journaliser(db, operateur, "INVENTAIRE_DEBUT", "inventaire", ref, details)
    db.commit()
    return resume(db, ref)


# ---------- Lignes ----------
def _ecart(etat_attendu: str, present: bool | None, etat_constate: str | None) -> bool:
    if not present:
        return False
    return etat_attendu == "en_pret" or (etat_attendu == "disponible" and etat_constate in ETATS_DEGRADES)


def _etat_attendu(m: Materiel, inv: Inventaire | None) -> str:
    """État de la fiche : celui du moment tant que l'inventaire est ouvert, celui de la clôture ensuite."""
    if inv is None:
        return m.etat
    if inv.etat_attendu:
        return inv.etat_attendu
    if not inv.present:
        # Clôturé avant la base v3 : seul le prêt était noté. Un manquant prêté depuis reste un manquant.
        if inv.remarque == MARQUE_PRET:
            return "en_pret"
        return "disponible" if m.etat == "en_pret" else m.etat
    return m.etat


def _ligne(m: Materiel, inv: Inventaire | None, cloture: bool) -> LigneInventaire:
    present: bool | None = inv.present if inv is not None else (False if cloture else None)
    etat_attendu = _etat_attendu(m, inv)
    return LigneInventaire(
        materiel_id=m.id,
        reference=m.reference,
        designation=m.designation,
        code_barre=m.code_barre,
        categorie_nom=m.categorie.nom if m.categorie else None,
        etat_attendu=etat_attendu,
        present=present,
        etat_constate=inv.etat_constate if inv is not None else None,
        date=inv.date_inventaire if inv is not None else None,
        remarque=inv.remarque if inv is not None else None,
        ecart=_ecart(etat_attendu, present, inv.etat_constate if inv is not None else None),
    )


def _pointages(db: Session, ref: str) -> dict[int, Inventaire]:
    return {i.materiel_id: i for i in db.scalars(select(Inventaire).where(Inventaire.reference_session == ref))}


def _lignes(db: Session, ref: str, cloture: bool) -> list[LigneInventaire]:
    pointages = _pointages(db, ref)
    if cloture:
        materiels = {
            m.id: m
            for m in db.scalars(select(Materiel).where(Materiel.id.in_(pointages.keys()))).unique()
        }
        lignes = [_ligne(materiels[mid], inv, True) for mid, inv in pointages.items() if mid in materiels]
    else:
        lignes = [
            _ligne(m, pointages.get(m.id), False)
            for m in db.scalars(select(Materiel)).unique()
        ]
    return sorted(lignes, key=lambda l: l.reference)


def _compter(lignes: list[LigneInventaire]) -> dict[str, int]:
    presents = sum(1 for l in lignes if l.present)
    en_pret = sum(1 for l in lignes if not l.present and l.etat_attendu == "en_pret")
    return {
        "nb_attendus": len(lignes),
        "nb_presents": presents,
        "nb_en_pret": en_pret,
        "nb_manquants": len(lignes) - presents - en_pret,
        "nb_ecarts": sum(1 for l in lignes if l.ecart),
    }


def _compteurs_figes(cloture: Journal | None) -> dict[str, int] | None:
    """Compteurs du jour de la clôture, notés dans le journal (None : inventaire en cours ou non lisible)."""
    if cloture is None or not cloture.details:
        return None
    try:
        charge = json.loads(cloture.details)
        return {k: int(charge[k]) for k in COMPTEURS}
    except (ValueError, KeyError, TypeError):
        return None


def _resume(debut: Journal, cloture: Journal | None, compteurs: dict[str, int]) -> InventaireResume:
    return InventaireResume(
        reference_session=debut.entite_id or "",
        debut=debut.date,
        fin=cloture.date if cloture else None,
        observateur=debut.utilisateur_nom,
        cloture=cloture is not None,
        **compteurs,
    )


def resume(db: Session, ref: str) -> InventaireResume:
    debut, cloture = _session(db, ref)
    compteurs = _compteurs_figes(cloture) or _compter(_lignes(db, ref, cloture is not None))
    return _resume(debut, cloture, compteurs)


def detail(db: Session, ref: str) -> InventaireDetail:
    debut, cloture = _session(db, ref)
    lignes = _lignes(db, ref, cloture is not None)
    compteurs = _compteurs_figes(cloture) or _compter(lignes)
    return InventaireDetail(**_resume(debut, cloture, compteurs).model_dump(), lignes=lignes)


def lister(db: Session) -> list[InventaireResume]:
    debuts = db.scalars(
        select(Journal).where(Journal.action == "INVENTAIRE_DEBUT").order_by(Journal.date.desc())
    ).all()
    resultats = []
    for debut in debuts:
        ref = debut.entite_id or ""
        cloture = _cloture(db, ref)
        compteurs = _compteurs_figes(cloture) or _compter(_lignes(db, ref, cloture is not None))
        resultats.append(_resume(debut, cloture, compteurs))
    return resultats


# ---------- Scan et clôture ----------
def scanner(db: Session, ref: str, data: ScanInventaireIn, operateur: Operateur) -> ScanInventaireOut:
    _, cloture = _session(db, ref)
    if cloture is not None:
        raise ErreurMetier("Cet inventaire est clôturé : il n'est plus possible de pointer du matériel.")
    code = data.code_barre.strip()
    m = db.scalar(
        select(Materiel).where(
            or_(func.lower(Materiel.code_barre) == code.lower(), func.lower(Materiel.reference) == code.lower())
        )
    )
    if m is None:
        raise Introuvable(f"Aucun matériel ne porte le code « {code} ».")
    existant = db.scalar(
        select(Inventaire).where(Inventaire.reference_session == ref, Inventaire.materiel_id == m.id)
    )
    if existant is not None:
        return ScanInventaireOut(
            deja_scanne=True,
            message=f"« {m.reference} » a déjà été pointé.",
            ligne=_ligne(m, existant, False),
            resume=resume(db, ref),
        )
    inv = Inventaire(
        materiel_id=m.id,
        reference_session=ref,
        date_inventaire=utcnow(),
        present=True,
        etat_constate=data.etat_constate,
        observateur=operateur.nom_complet,
        remarque=(data.remarque or "").strip() or None,
    )
    db.add(inv)
    db.commit()
    ligne = _ligne(m, inv, False)
    message = f"« {m.reference} » pointé."
    if m.etat == "en_pret":
        message = f"« {m.reference} » pointé — attention : il est enregistré comme en prêt."
    elif ligne.ecart:
        message = f"« {m.reference} » pointé — état constaté différent de l'état enregistré."
    return ScanInventaireOut(deja_scanne=False, message=message, ligne=ligne, resume=resume(db, ref))


def annuler_pointage(db: Session, ref: str, materiel_id: int, operateur: Operateur | None) -> InventaireResume:
    _, cloture = _session(db, ref)
    if cloture is not None:
        raise ErreurMetier("Cet inventaire est clôturé.")
    inv = db.scalar(
        select(Inventaire).where(Inventaire.reference_session == ref, Inventaire.materiel_id == materiel_id)
    )
    if inv is None:
        raise Introuvable("Ce matériel n'a pas été pointé.")
    m = db.get(Materiel, materiel_id)
    journaliser(db, operateur, "INVENTAIRE_ANNULATION", "inventaire", ref,
                {"reference": m.reference if m else materiel_id})
    db.delete(inv)
    db.commit()
    return resume(db, ref)


def cloturer(db: Session, ref: str, operateur: Operateur) -> InventaireDetail:
    _, cloture = _session(db, ref)
    if cloture is not None:
        raise ErreurMetier("Cet inventaire est déjà clôturé.")
    pointages = _pointages(db, ref)
    maintenant = utcnow()
    for m in db.scalars(select(Materiel)).unique():
        if m.id in pointages:
            pointages[m.id].etat_attendu = m.etat
            continue
        db.add(
            Inventaire(
                materiel_id=m.id,
                reference_session=ref,
                date_inventaire=maintenant,
                present=False,
                etat_attendu=m.etat,
                observateur=operateur.nom_complet,
                remarque=MARQUE_PRET if m.etat == "en_pret" else None,
            )
        )
    db.flush()
    compteurs = _compter(_lignes(db, ref, True))
    journaliser(db, operateur, "INVENTAIRE_CLOTURE", "inventaire", ref, dict(compteurs))
    db.commit()
    return detail(db, ref)
