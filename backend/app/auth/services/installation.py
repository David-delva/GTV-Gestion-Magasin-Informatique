"""Premier lancement (création du Super Admin) et récupération administrateur contrôlée."""
from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import __version__
from app.auth.models import CodeRecuperation, Compte
from app.auth.schemas import CompteCreate, EtatInstallationOut, InstallationIn, RecuperationIn
from app.auth.services import comptes, sessions, verrous
from app.auth.services.journal import journaliser
from app.auth.services.verrou_global import VERROU
from app.bases import utcnow
from app.config import dossier_gtvstock
from app.core.errors import ErreurMetier
from app.core.security import HACHAGE_FICTIF, hash_password, normaliser_code, nouveau_code_recuperation, \
    verify_password

MESSAGE_RECUPERATION = "Adresse ou code de récupération invalide."


def _cle_verrou_recuperation(email: str) -> str:
    # Préfixée et propre à chaque compte : un verrouillage de récupération sur une adresse ne doit
    # ni se confondre avec la clé de connexion, ni bloquer la récupération des autres comptes.
    return f"recup:{email.strip().lower()}"


def est_installe(db: Session) -> bool:
    return db.scalar(select(func.count()).select_from(Compte).where(Compte.super_admin.is_(True))) != 0


def gtvstock_detecte() -> str | None:
    dossier = dossier_gtvstock()
    return str(dossier) if (dossier / "gtv_stock.db").is_file() else None


def etat(db: Session, magasin_vide: bool) -> EtatInstallationOut:
    installe = est_installe(db)
    # Une fois installée, cette route reste accessible sans authentification (l'écran de connexion
    # en a besoin) : elle ne doit alors plus révéler le chemin détecté (nom d'utilisateur Windows).
    # L'écran Sauvegardes, authentifié, l'obtient par GET /auth/gtvstock-detecte.
    chemin = None if installe else gtvstock_detecte()
    return EtatInstallationOut(installe=installe, gtvstock_detecte=chemin, magasin_vide=magasin_vide,
                               version=__version__)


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
    from app.admin.services import sauvegardes

    # Le même verrou que l'import GTV Stock du premier lancement : sans lui, un import en cours
    # (opérateur encore None) pourrait aboutir après cette installation sans le revoir.
    with VERROU, sauvegardes.Operation():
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
                CompteCreate(nom_complet=data.nom_complet, email=data.email, password=data.password,
                             super_admin=True),
                None,
                doit_changer=False,
            )
        code = _nouveau_code(db, compte)
        journaliser(db, compte, "INSTALLATION", "compte", compte.id, {"email": compte.email})
        db.commit()
        db.refresh(compte)
        return compte, code


def nouveau_code(db: Session, compte_id: int) -> str:
    with VERROU:
        compte = comptes.get(db, compte_id)
        if not compte.super_admin:
            raise ErreurMetier("Seul un Super Admin dispose d'un code de récupération.", 403)
        if compte.doit_changer_mdp:
            # Session ouverte avec un mot de passe provisoire : exiger() applique cette règle sur
            # le reste de l'application, et un code de récupération généré sans confirmation du mot
            # de passe actuel ne doit pas y échapper.
            raise ErreurMetier("Vous devez d'abord changer votre mot de passe (page Mon compte).", 403)
        code = _nouveau_code(db, compte)
        journaliser(db, compte, "RECUPERATION_ADMIN", "compte", compte.id, {"operation": "nouveau code généré"})
        db.commit()
        return code


def recuperer(db: Session, data: RecuperationIn) -> str:
    """Réinitialise le mot de passe d'un Super Admin actif avec son code de récupération.

    Soumis au verrouillage (compteur persistant par adresse). Révoque toutes ses sessions, débloque
    le compte et renvoie un nouveau code (l'ancien est consommé).
    """
    with VERROU:
        cle = _cle_verrou_recuperation(data.email)
        restant = verrous.secondes_restantes(db, cle)
        if restant:
            raise ErreurMetier(verrous.message_blocage(restant), 429)
        compte = comptes.par_email(db, data.email)
        code_saisi = normaliser_code(data.code)
        # Un compte désactivé (ou rétrogradé) ne doit jamais être réactivé par un code : même si
        # celui-ci n'a pas encore été invalidé, il est traité comme introuvable.
        eligible = compte is not None and compte.super_admin and compte.actif
        trouve: CodeRecuperation | None = None
        if eligible:
            for candidat in db.scalars(select(CodeRecuperation).where(
                CodeRecuperation.compte_id == compte.id, CodeRecuperation.utilise_le.is_(None)
            )):
                if verify_password(code_saisi, candidat.code_hash):
                    trouve = candidat
                    break
        else:
            # Même coût bcrypt que la boucle ci-dessus : le délai de réponse ne doit pas révéler si
            # l'adresse correspond à un Super Admin actif.
            verify_password(code_saisi, HACHAGE_FICTIF)
        if not eligible or trouve is None:
            bloque = verrous.enregistrer_echec(db, cle)
            journaliser(db, None, "RECUPERATION_ECHEC", "compte", compte.id if compte else None,
                        {"email": data.email}, nom=data.email)
            db.commit()
            if bloque:
                raise ErreurMetier(verrous.message_blocage(verrous.duree_blocage_minutes(db) * 60), 429)
            raise ErreurMetier(MESSAGE_RECUPERATION, 401)
        # Consommation conditionnelle : si une autre requête concurrente a déjà consommé ce même
        # code (même copie utilisée deux fois à la fois), celle-ci s'arrête ici au lieu d'écraser
        # le mot de passe et le nouveau code déjà émis par la première.
        consomme = db.execute(
            update(CodeRecuperation)
            .where(CodeRecuperation.id == trouve.id, CodeRecuperation.utilise_le.is_(None))
            .values(utilise_le=utcnow())
        )
        if consomme.rowcount != 1:
            raise ErreurMetier(MESSAGE_RECUPERATION, 401)
        compte.password_hash = hash_password(data.nouveau_mot_de_passe)
        compte.actif = True
        compte.doit_changer_mdp = False
        compte.motif_desactivation = None
        verrous.reinitialiser(db, comptes.cle_verrou_login(compte.email))
        verrous.reinitialiser(db, cle)
        sessions.revoquer_compte(db, compte.id)
        code = _nouveau_code(db, compte)
        journaliser(db, compte, "RECUPERATION_ADMIN", "compte", compte.id, {"operation": "mot de passe réinitialisé"})
        db.commit()
        return code
