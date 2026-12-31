"""Connexion, session, mot de passe, premier lancement et récupération administrateur."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.schemas import (
    CodeRecuperationOut,
    EtatInstallationOut,
    GtvStockDetecteOut,
    InstallationIn,
    LoginIn,
    MoiOut,
    MonMotDePasseIn,
    RecuperationIn,
    SessionOut,
)
from app.auth.services import comptes as svc
from app.auth.services import installation, sessions
from app.auth.services.journal import journaliser
from app.bases.auth import get_db_auth
from app.bases.magasin import get_db_magasin
from app.core.deps import CompteCourant, exiger, get_compte_courant

router = APIRouter(prefix="/auth", tags=["authentification"])

MESSAGE_CODE = (
    "Conservez ce code de récupération en lieu sûr (imprimé, sous enveloppe). Il permet de réinitialiser "
    "le mot de passe du Super Admin en cas d'oubli. Il ne sera plus jamais affiché."
)


def magasin_vide(db_magasin: Session) -> bool:
    from app.magasin.models import Materiel, Mouvement

    return (db_magasin.scalar(select(func.count()).select_from(Materiel)) or 0) == 0 and (
        db_magasin.scalar(select(func.count()).select_from(Mouvement)) or 0
    ) == 0


@router.get("/etat-installation", response_model=EtatInstallationOut)
def etat_installation(
    db: Session = Depends(get_db_auth), db_magasin: Session = Depends(get_db_magasin)
) -> EtatInstallationOut:
    return installation.etat(db, magasin_vide(db_magasin))


@router.get(
    "/gtvstock-detecte", response_model=GtvStockDetecteOut, dependencies=[Depends(exiger("admin.sauvegardes"))],
)
def gtvstock_detecte_route(db_magasin: Session = Depends(get_db_magasin)) -> GtvStockDetecteOut:
    """Chemin détecté une fois l'application installée (page Sauvegardes). Réservé au Super Admin :
    GET /auth/etat-installation ne le révèle plus après l'installation (nom d'utilisateur Windows)."""
    return GtvStockDetecteOut(gtvstock_detecte=installation.gtvstock_detecte(), magasin_vide=magasin_vide(db_magasin))


@router.post("/installation", response_model=CodeRecuperationOut, status_code=201)
def installer(data: InstallationIn, db: Session = Depends(get_db_auth)) -> CodeRecuperationOut:
    """Création du premier Super Admin. Refusé (409) dès qu'un Super Admin existe."""
    _, code = installation.installer(db, data)
    return CodeRecuperationOut(code_recuperation=code, message=MESSAGE_CODE)


@router.post("/login", response_model=SessionOut)
def login(data: LoginIn, db: Session = Depends(get_db_auth)) -> SessionOut:
    compte, jeton = svc.authentifier(db, data.email, data.password)
    return SessionOut(access_token=jeton, user=svc.vers_moi(db, compte))


@router.post("/logout", status_code=204)
def logout(compte: CompteCourant = Depends(get_compte_courant), db: Session = Depends(get_db_auth)) -> Response:
    sessions.fermer(db, compte.session_id)
    journaliser(db, compte, "DECONNEXION", "compte", compte.id)
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=MoiOut)
def me(compte: CompteCourant = Depends(get_compte_courant), db: Session = Depends(get_db_auth)) -> MoiOut:
    return svc.vers_moi(db, svc.get(db, compte.id))


@router.post("/activite", status_code=204)
def activite(compte: CompteCourant = Depends(get_compte_courant), db: Session = Depends(get_db_auth)) -> Response:
    """Signal d'activité envoyé par l'interface (souris, clavier) pour prolonger la session."""
    sessions.signaler_activite(db, compte.session_id)
    return Response(status_code=204)


@router.put("/mot-de-passe", response_model=MoiOut)
def mon_mot_de_passe(
    data: MonMotDePasseIn, compte: CompteCourant = Depends(get_compte_courant), db: Session = Depends(get_db_auth)
) -> MoiOut:
    c = svc.changer_mon_mot_de_passe(db, compte.id, compte.session_id, data.ancien_mot_de_passe,
                                     data.nouveau_mot_de_passe)
    return svc.vers_moi(db, c)


@router.post("/recuperation", response_model=CodeRecuperationOut)
def recuperation(data: RecuperationIn, db: Session = Depends(get_db_auth)) -> CodeRecuperationOut:
    code = installation.recuperer(db, data)
    return CodeRecuperationOut(code_recuperation=code, message=MESSAGE_CODE)


@router.post("/code-recuperation", response_model=CodeRecuperationOut)
def regenerer_code(
    compte: CompteCourant = Depends(get_compte_courant), db: Session = Depends(get_db_auth)
) -> CodeRecuperationOut:
    """Le Super Admin connecté génère un nouveau code (l'ancien devient inutilisable)."""
    code = installation.nouveau_code(db, compte.id)
    return CodeRecuperationOut(code_recuperation=code, message=MESSAGE_CODE)
