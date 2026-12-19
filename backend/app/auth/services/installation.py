"""Premier lancement (création du Super Admin) et récupération administrateur contrôlée."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.auth.models import CodeRecuperation, Compte
from app.auth.schemas import CompteCreate, EtatInstallationOut, InstallationIn, RecuperationIn
from app.auth.services import comptes, sessions, verrous
from app.auth.services.journal import journaliser
from app.bases import utcnow
from app.config import dossier_gtvstock
from app.core.errors import ErreurMetier
from app.core.security import hash_password, normaliser_code, nouveau_code_recuperation, verify_password

CLE_VERROU_RECUPERATION = "recuperation-admin"
MESSAGE_RECUPERATION = "Adresse ou code de récupération invalide."


def est_installe(db: Session) -> bool:
    return db.scalar(select(func.count()).select_from(Compte).where(Compte.super_admin.is_(True))) != 0


def gtvstock_detecte() -> str | None:
    dossier = dossier_gtvstock()
    return str(dossier) if (dossier / "gtv_stock.db").is_file() else None


def etat(db: Session, magasin_vide: bool) -> EtatInstallationOut:
    return EtatInstallationOut(
        installe=est_installe(db), gtvstock_detecte=gtvstock_detecte(), magasin_vide=magasin_vide,
        version=__version__,
    )


def _nouveau_code(db: Session, compte: Compte) -> str:
    """Invalide les anciens codes du compte et en crée un nouveau (affiché une seule fois)."""
    for ancien in db.scalars(select(CodeRecuperation).where(
        CodeRecuperation.compte_id == compte.id, CodeRecuperation.utilise_le.is_(None)
    )):
        ancien.utilise_le = utcnow()
    code = nouveau_code_recuperation()
    db.add(CodeRecuperation(compte_id=compte.id, code_hash=hash_password(code)))
    return code


def installer(db: Session, data: InstallationIn) -> tuple[Compte, str]:
    if est_installe(db):
        raise ErreurMetier("L'application est déjà installée : connectez-vous avec un compte existant.", 409)
    existant = comptes.par_email(db, data.email)
    if existant is not None:
        # Compte importé de GTV Stock avec la même adresse : il devient le Super Admin.
        existant.nom_complet = data.nom_complet
        existant.password_hash = hash_password(data.password)
        existant.super_admin = True
        existant.actif = True
        existant.doit_changer_mdp = False
        existant.motif_desactivation = None
        compte = existant
        db.flush()
    else:
        compte = comptes.creer(
            db,
            CompteCreate(nom_complet=data.nom_complet, email=data.email, password=data.password, super_admin=True),
            None,
            doit_changer=False,
        )
    code = _nouveau_code(db, compte)
    journaliser(db, compte, "INSTALLATION", "compte", compte.id, {"email": compte.email})
    db.commit()
    db.refresh(compte)
    return compte, code


def nouveau_code(db: Session, compte_id: int) -> str:
    compte = comptes.get(db, compte_id)
    if not compte.super_admin:
        raise ErreurMetier("Seul un Super Admin dispose d'un code de récupération.", 403)
    code = _nouveau_code(db, compte)
    journaliser(db, compte, "RECUPERATION_ADMIN", "compte", compte.id, {"operation": "nouveau code généré"})
    db.commit()
    return code


def recuperer(db: Session, data: RecuperationIn) -> str:
    """Réinitialise le mot de passe d'un Super Admin avec son code de récupération.

    Soumis au verrouillage (compteur persistant). Révoque toutes ses sessions, débloque le compte et
    renvoie un nouveau code (l'ancien est consommé).
    """
    restant = verrous.secondes_restantes(db, CLE_VERROU_RECUPERATION)
    if restant:
        raise ErreurMetier(verrous.message_blocage(restant), 429)
    compte = comptes.par_email(db, data.email)
    code_saisi = normaliser_code(data.code)
    trouve: CodeRecuperation | None = None
    if compte is not None and compte.super_admin:
        for candidat in db.scalars(select(CodeRecuperation).where(
            CodeRecuperation.compte_id == compte.id, CodeRecuperation.utilise_le.is_(None)
        )):
            if verify_password(code_saisi, candidat.code_hash):
                trouve = candidat
                break
    if compte is None or trouve is None:
        bloque = verrous.enregistrer_echec(db, CLE_VERROU_RECUPERATION)
        journaliser(db, None, "RECUPERATION_ECHEC", "compte", compte.id if compte else None,
                    {"email": data.email}, nom=data.email)
        db.commit()
        if bloque:
            raise ErreurMetier(verrous.message_blocage(verrous.duree_blocage_minutes(db) * 60), 429)
        raise ErreurMetier(MESSAGE_RECUPERATION, 401)
    trouve.utilise_le = utcnow()
    compte.password_hash = hash_password(data.nouveau_mot_de_passe)
    compte.actif = True
    compte.doit_changer_mdp = False
    compte.motif_desactivation = None
    verrous.reinitialiser(db, compte.email)
    verrous.reinitialiser(db, CLE_VERROU_RECUPERATION)
    sessions.revoquer_compte(db, compte.id)
    code = _nouveau_code(db, compte)
    journaliser(db, compte, "RECUPERATION_ADMIN", "compte", compte.id, {"operation": "mot de passe réinitialisé"})
    db.commit()
    return code
