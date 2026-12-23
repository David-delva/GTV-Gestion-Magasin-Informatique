"""Comptes : connexion, création, modification, rôles par secteur, mots de passe."""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.models import Compte, RoleCompte
from app.auth.schemas import CompteCreate, CompteOut, CompteUpdate, MoiOut, RolesSecteurs
from app.auth.services import parametres, sessions, verrous
from app.auth.services.journal import journaliser
from app.bases import utcnow
from app.core.commun import paginer
from app.core.errors import ErreurMetier, Introuvable
from app.core.journal import Operateur, differences
from app.core.permissions import SECTEURS, permissions_de
from app.core.security import hash_password, verify_password
from app.core.commun import appliquer_tri

MESSAGE_LOGIN = "Identifiants invalides ou compte non autorisé."


def roles_de(compte: Compte) -> dict[str, str]:
    return {r.secteur: r.role for r in compte.roles}


def vers_out(c: Compte) -> CompteOut:
    return CompteOut(
        id=c.id, email=c.email, nom_complet=c.nom_complet, service=c.service, telephone=c.telephone,
        super_admin=c.super_admin, actif=c.actif, doit_changer_mdp=c.doit_changer_mdp,
        motif_desactivation=c.motif_desactivation, roles=RolesSecteurs(**roles_de(c)),
        cree_le=c.cree_le, derniere_connexion=c.derniere_connexion,
    )


def vers_moi(db: Session, c: Compte) -> MoiOut:
    base = vers_out(c)
    return MoiOut(
        **base.model_dump(),
        permissions=sorted(permissions_de(c.super_admin, roles_de(c))),
        inactivite_minutes=parametres.entier(db, "inactivite_minutes"),
    )


def par_email(db: Session, email: str) -> Compte | None:
    return db.scalar(select(Compte).where(func.lower(Compte.email) == email.strip().lower()))


def get(db: Session, compte_id: int) -> Compte:
    c = db.get(Compte, compte_id)
    if c is None:
        raise Introuvable("Compte introuvable.")
    return c


def a_un_acces(c: Compte) -> bool:
    return c.super_admin or bool(c.roles)


def authentifier(db: Session, email: str, mot_de_passe: str) -> tuple[Compte, str]:
    """Vérifie les identifiants et ouvre une session. Message générique en cas d'échec.

    Compteur d'échecs persistant : après N échecs dans la fenêtre, l'identifiant est bloqué (429).
    """
    restant = verrous.secondes_restantes(db, email)
    if restant:
        raise ErreurMetier(verrous.message_blocage(restant), 429)
    compte = par_email(db, email)
    if (
        compte is None
        or not compte.actif
        or not a_un_acces(compte)
        or not verify_password(mot_de_passe, compte.password_hash)
    ):
        bloque = verrous.enregistrer_echec(db, email)
        cible = email.strip().lower()[:150]
        journaliser(db, None, "CONNEXION_ECHEC", "compte", compte.id if compte else None, {"email": cible}, nom=cible)
        if bloque:
            journaliser(db, None, "COMPTE_BLOQUE", "compte", compte.id if compte else None,
                        {"email": cible, "duree": f"{verrous.duree_blocage_minutes(db)} min"}, nom=cible)
        db.commit()
        if bloque:
            raise ErreurMetier(verrous.message_blocage(verrous.duree_blocage_minutes(db) * 60), 429)
        raise ErreurMetier(MESSAGE_LOGIN, 401)
    verrous.reinitialiser(db, email)
    compte.derniere_connexion = utcnow()
    jeton = sessions.ouvrir(db, compte)
    journaliser(db, compte, "CONNEXION", "compte", compte.id)
    db.commit()
    db.refresh(compte)
    return compte, jeton


def _verifier_email(db: Session, email: str, exclure_id: int | None = None) -> None:
    requete = select(Compte.id).where(func.lower(Compte.email) == email.lower())
    if exclure_id is not None:
        requete = requete.where(Compte.id != exclure_id)
    if db.scalar(requete) is not None:
        raise ErreurMetier("Cette adresse e-mail est déjà utilisée par un autre compte.")


def _appliquer_roles(c: Compte, roles: RolesSecteurs) -> None:
    voulus = {s: getattr(roles, s) for s in SECTEURS}
    for r in list(c.roles):
        if voulus.get(r.secteur) is None:
            c.roles.remove(r)
        elif voulus[r.secteur] != r.role:
            r.role = voulus[r.secteur]  # type: ignore[assignment]
    existants = {r.secteur for r in c.roles}
    for secteur, role in voulus.items():
        if role is not None and secteur not in existants:
            c.roles.append(RoleCompte(secteur=secteur, role=role))


def _libelle_roles(super_admin: bool, roles: dict[str, str]) -> str:
    morceaux = ["super_admin"] if super_admin else []
    morceaux += [f"{s}:{r}" for s, r in sorted(roles.items())]
    return ", ".join(morceaux) or "aucun"


COLONNES_TRI = {
    "nom_complet": func.lower(Compte.nom_complet),
    "email": func.lower(Compte.email),
    "service": func.lower(Compte.service),
    "actif": Compte.actif,
    "derniere_connexion": Compte.derniere_connexion,
    "cree_le": Compte.cree_le,
}


def lister(
    db: Session, *, q: str | None = None, actif: bool | None = None, tri: str | None = None, page: int = 1,
    page_size: int = 50,
) -> tuple[list[CompteOut], int, int, int]:
    requete = select(Compte)
    if actif is not None:
        requete = requete.where(Compte.actif == actif)
    if q and q.strip():
        motif = f"%{q.strip().lower()}%"
        requete = requete.where(or_(
            func.lower(Compte.nom_complet).like(motif),
            func.lower(Compte.email).like(motif),
            func.lower(Compte.service).like(motif),
        ))
    requete = appliquer_tri(requete.order_by(Compte.nom_complet.asc(), Compte.id.asc()), tri, COLONNES_TRI)
    items, total, page, page_size = paginer(db, requete, page, page_size)
    return [vers_out(c) for c in items], total, page, page_size


def creer(db: Session, data: CompteCreate, operateur: Operateur | None, *, doit_changer: bool = True) -> Compte:
    _verifier_email(db, data.email)
    if not data.super_admin and data.roles.magasin is None and data.roles.informatique is None:
        raise ErreurMetier("Attribuez au moins un rôle (Magasin ou Informatique) ou le profil Super Admin.")
    c = Compte(
        email=data.email, nom_complet=data.nom_complet, service=data.service, telephone=data.telephone,
        password_hash=hash_password(data.password), super_admin=data.super_admin, actif=True,
        # Mot de passe choisi par un administrateur : le titulaire le remplace à sa première connexion.
        doit_changer_mdp=doit_changer,
    )
    _appliquer_roles(c, data.roles)
    db.add(c)
    db.flush()
    journaliser(db, operateur, "COMPTE_CREE", "compte", c.id,
                {"nom": c.nom_complet, "email": c.email, "droits": _libelle_roles(c.super_admin, roles_de(c))})
    db.commit()
    db.refresh(c)
    return c


def _nb_super_admins_actifs(db: Session, exclure_id: int | None = None) -> int:
    requete = select(func.count()).select_from(Compte).where(Compte.super_admin.is_(True), Compte.actif.is_(True))
    if exclure_id is not None:
        requete = requete.where(Compte.id != exclure_id)
    return int(db.scalar(requete) or 0)


def modifier(db: Session, compte_id: int, data: CompteUpdate, operateur: Operateur) -> CompteOut:
    c = get(db, compte_id)
    champs = data.model_dump(exclude_unset=True)
    for cle in ("nom_complet", "email", "super_admin", "actif"):
        if cle in champs and champs[cle] is None:
            del champs[cle]
    roles = data.roles if "roles" in champs and data.roles is not None else None
    champs.pop("roles", None)

    if c.id == operateur.id:
        if champs.get("actif") is False:
            raise ErreurMetier("Vous ne pouvez pas désactiver votre propre compte.")
        if champs.get("super_admin") is False:
            raise ErreurMetier("Vous ne pouvez pas retirer votre propre profil Super Admin.")
    retire_admin = c.super_admin and (champs.get("super_admin") is False or champs.get("actif") is False)
    if retire_admin and _nb_super_admins_actifs(db, exclure_id=c.id) == 0:
        raise ErreurMetier("Il doit rester au moins un Super Admin actif.")
    if "email" in champs:
        _verifier_email(db, champs["email"], exclure_id=c.id)

    droits_avant = _libelle_roles(c.super_admin, roles_de(c))
    avant = {k: getattr(c, k) for k in champs}
    for cle, valeur in champs.items():
        setattr(c, cle, valeur)
    if roles is not None:
        _appliquer_roles(c, roles)
    if not c.super_admin and not c.roles:
        raise ErreurMetier("Un compte doit garder au moins un rôle ou le profil Super Admin.")
    if champs.get("actif") is True:
        c.motif_desactivation = None
    db.flush()
    droits_apres = _libelle_roles(c.super_admin, roles_de(c))

    modifs = differences(avant, champs)
    modifs.pop("super_admin", None)
    if modifs:
        action = "COMPTE_MODIFIE"
        if "actif" in modifs:
            action = "COMPTE_REACTIVE" if c.actif else "COMPTE_DESACTIVE"
        journaliser(db, operateur, action, "compte", c.id, {"nom": c.nom_complet, **modifs})
    if droits_avant != droits_apres:
        journaliser(db, operateur, "DROITS_MODIFIES", "compte", c.id,
                    {"nom": c.nom_complet, "droits": f"{droits_avant} → {droits_apres}"})
    if droits_avant != droits_apres or champs.get("actif") is False or "email" in modifs:
        # Les droits ont changé : les sessions ouvertes doivent être reprises.
        sessions.revoquer_compte(db, c.id)
    db.commit()
    db.refresh(c)
    return vers_out(c)


def mot_de_passe_provisoire(db: Session, compte_id: int, nouveau: str, operateur: Operateur) -> None:
    c = get(db, compte_id)
    c.password_hash = hash_password(nouveau)
    c.doit_changer_mdp = c.id != operateur.id
    verrous.reinitialiser(db, c.email)
    if c.id != operateur.id:
        sessions.revoquer_compte(db, c.id)
    journaliser(db, operateur, "MDP_REINITIALISE", "compte", c.id, {"nom": c.nom_complet})
    db.commit()


def changer_mon_mot_de_passe(db: Session, compte_id: int, session_id: int, ancien: str, nouveau: str) -> Compte:
    c = get(db, compte_id)
    if not verify_password(ancien, c.password_hash):
        raise ErreurMetier("Mot de passe actuel incorrect.")
    if ancien == nouveau:
        raise ErreurMetier("Le nouveau mot de passe doit être différent de l'actuel.")
    c.password_hash = hash_password(nouveau)
    c.doit_changer_mdp = False
    c.motif_desactivation = None
    sessions.revoquer_compte(db, c.id, sauf_session=session_id)
    journaliser(db, c, "MDP_CHANGE", "compte", c.id)
    db.commit()
    db.refresh(c)
    return c
