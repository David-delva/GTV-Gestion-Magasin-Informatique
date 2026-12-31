"""Pièces des dossiers : fichiers dans <racine>\\files\\rh\\documents\\<agent_id>\\<uuid>.<ext>."""
from __future__ import annotations

import shutil
import uuid
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.config import dossier_documents_rh
from app.core.commun import aujourd_hui_local, paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.fichiers import NOM_FICHIER, TAILLE_MAX, TYPES_MIME, detecter_format, nom_affiche
from app.core.journal import Operateur, differences
from app.rh.models import Agent, Document
from app.rh.schemas import DocumentOut, DocumentUpdate
from app.rh.services import agents
from app.rh.services.journal import journaliser

NB_MAX = 100  # documents par dossier
SEUIL_JOURS = 90
LIBELLES_CATEGORIE = {
    "cv": "CV", "identite": "Pièce d'identité", "contrat": "Contrat", "diplome": "Diplôme", "arrete": "Arrêté",
    "attestation": "Attestation", "cnss": "CNSS", "cnamgs": "CNAMGS", "justificatif": "Justificatif",
    "autre": "Autre",
}


def etat(expiration: date | None, aujourd_hui: date) -> tuple[str, int | None]:
    if expiration is None:
        return "sans_echeance", None
    reste = (expiration - aujourd_hui).days
    if reste < 0:
        return "expire", reste
    return ("echeance" if reste <= SEUIL_JOURS else "valide"), reste


def vers_out(d: Document) -> DocumentOut:
    code, reste = etat(d.date_expiration, aujourd_hui_local())
    return DocumentOut(
        id=d.id, agent_id=d.agent_id, agent_nom=d.agent.nom_complet, categorie=d.categorie,  # type: ignore[arg-type]
        titre=d.titre, nom_original=d.nom_original, type_mime=d.type_mime, taille=d.taille,
        date_expiration=d.date_expiration, etat=code, jours_restants=reste,  # type: ignore[arg-type]
        ajoute_le=d.ajoute_le, ajoute_par=d.ajoute_par,
    )


def get(db: Session, document_id: int) -> Document:
    d = db.get(Document, document_id)
    if d is None or d.supprime_le is not None or d.agent.supprime_le is not None:
        raise Introuvable("Document introuvable.")
    return d


def chemin(d: Document) -> Path:
    if not NOM_FICHIER.match(d.fichier):
        raise Introuvable("Document introuvable.")
    return dossier_documents_rh() / str(d.agent_id) / d.fichier


def _requete_visibles():  # type: ignore[no-untyped-def]
    return (
        select(Document)
        .join(Agent, Agent.id == Document.agent_id)
        .where(Document.supprime_le.is_(None), Agent.supprime_le.is_(None))
    )


def requete_echeance(echeance: str):  # type: ignore[no-untyped-def]
    """Documents expirés (« expire ») ou expirant dans les 30, 60 ou 90 jours, agents présents."""
    aujourd_hui = aujourd_hui_local()
    requete = (_requete_visibles().where(Agent.actif.is_(True), Document.date_expiration.is_not(None))
               .order_by(Document.date_expiration, Document.id))
    if echeance == "expire":
        return requete.where(Document.date_expiration < aujourd_hui)
    return requete.where(Document.date_expiration >= aujourd_hui,
                         Document.date_expiration <= aujourd_hui + timedelta(days=int(echeance)))


def lister(
    db: Session, *, q: str | None = None, categorie: str | None = None, agent_id: int | None = None,
    echeance: str | None = None, page: int = 1, page_size: int = 50,
) -> tuple[list[DocumentOut], int, int, int]:
    if echeance:
        requete = requete_echeance(echeance)
    else:
        requete = _requete_visibles().order_by(Document.ajoute_le.desc(), Document.id.desc())
    if categorie:
        requete = requete.where(Document.categorie == categorie)
    if agent_id is not None:
        requete = requete.where(Document.agent_id == agent_id)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Document.titre).like(motif), func.lower(Document.nom_original).like(motif),
            func.lower(Agent.nom_complet).like(motif), func.lower(Agent.matricule).like(motif),
        ))
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(d) for d in items], total, page, page_size


def ajouter(
    db: Session, agent_id: int, *, nom: str | None, categorie: str, titre: str | None,
    date_expiration: date | None, donnees: bytes, operateur: Operateur,
) -> DocumentOut:
    a = agents.get(db, agent_id)
    if not donnees:
        raise ErreurMetier("Fichier vide.")
    if len(donnees) > TAILLE_MAX:
        raise ErreurMetier("Fichier trop volumineux (10 Mo maximum).", 413)
    fmt = detecter_format(donnees)
    if fmt is None:
        raise ErreurMetier("Format non pris en charge : PDF, JPEG, PNG, WebP, texte, Word (.doc, .docx) ou Excel (.xlsx).")
    nb = db.scalar(select(func.count()).select_from(Document).where(Document.agent_id == a.id)) or 0
    if nb >= NB_MAX:
        raise ErreurMetier(f"Nombre maximal de documents atteint pour ce dossier ({NB_MAX}).")
    dossier = dossier_documents_rh() / str(a.id)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{uuid.uuid4().hex}.{fmt}"
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_bytes(donnees)
    temporaire.replace(fichier)
    original = nom_affiche(nom, fmt)
    d = Document(agent_id=a.id, categorie=categorie, titre=(titre or "").strip() or original[:150],
                 fichier=fichier.name, nom_original=original, type_mime=TYPES_MIME[fmt], taille=len(donnees),
                 date_expiration=date_expiration, ajoute_par=operateur.nom_complet)
    db.add(d)
    try:
        db.flush()
        journaliser(db, operateur, "DOCUMENT_AJOUTE", "document", d.id,
                    {"agent": a.nom_complet, "titre": d.titre, "categorie": LIBELLES_CATEGORIE[d.categorie]})
        db.commit()
    except Exception:
        db.rollback()
        fichier.unlink(missing_ok=True)
        raise
    db.refresh(d)
    return vers_out(d)


def consulter(db: Session, document_id: int, operateur: Operateur) -> tuple[Document, bytes]:
    """Contenu du fichier ; chaque téléchargement de pièce d'un dossier est tracé."""
    d = get(db, document_id)
    fichier = chemin(d)
    if not fichier.is_file():
        raise Introuvable("Fichier introuvable sur le disque.")
    contenu = fichier.read_bytes()
    journaliser(db, operateur, "DOCUMENT_CONSULTE", "document", d.id,
                {"agent": d.agent.nom_complet, "titre": d.titre})
    db.commit()
    return d, contenu


def modifier(db: Session, document_id: int, data: DocumentUpdate, operateur: Operateur) -> DocumentOut:
    d = get(db, document_id)
    champs = data.model_dump(exclude_unset=True)
    for cle in ("titre", "categorie"):
        if cle in champs and champs[cle] is None:
            del champs[cle]
    avant = {k: getattr(d, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(d, cle, valeur)
    modifs = differences(avant, champs)
    if modifs:
        journaliser(db, operateur, "DOCUMENT_MODIFIE", "document", d.id, {"agent": d.agent.nom_complet, **modifs})
    db.commit()
    return vers_out(d)


def mettre_a_la_corbeille(db: Session, document_id: int, operateur: Operateur) -> None:
    d = get(db, document_id)
    d.supprime_le = utcnow()
    d.supprime_par = operateur.nom_complet
    journaliser(db, operateur, "CORBEILLE_AJOUT", "document", d.id, {"agent": d.agent.nom_complet, "titre": d.titre})
    db.commit()


def supprimer_dossier(agent_id: int) -> None:
    shutil.rmtree(dossier_documents_rh() / str(agent_id), ignore_errors=True)
