"""Archive générale « Tout exporter » : Magasin et Informatique dans un même ZIP, selon les droits du compte."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth.services import parametres
from app.bases.auth import get_db_auth
from app.bases.informatique import get_db_info
from app.bases.magasin import get_db_magasin
from app.core.archive import MIME_ZIP, Fichier, zipper
from app.core.deps import CompteCourant, exiger_une_de
from app.core.errors import ErreurMetier
from app.core.pdf import horodatage
from app.informatique.routers.commun import piece
from app.informatique.services import archive as archive_info
from app.informatique.services import journal as journal_info
from app.magasin.services import archive as archive_magasin
from app.magasin.services import journal as journal_magasin

router = APIRouter(prefix="/exports", tags=["admin : exports"])


@router.get("/archive.zip")
def archive_generale(
    date_debut: date | None = None,
    date_fin: date | None = None,
    compte: CompteCourant = Depends(exiger_une_de("magasin.exports", "informatique.exports")),
    db_magasin: Session = Depends(get_db_magasin),
    db_info: Session = Depends(get_db_info),
    db_auth: Session = Depends(get_db_auth),
) -> Response:
    """Un dossier par secteur que le compte a le droit d'exporter (magasin/, informatique/)."""
    if date_debut and date_fin and date_debut > date_fin:
        raise ErreurMetier("La date de début doit précéder la date de fin.")
    auteur = compte.nom_complet
    fichiers: list[Fichier] = []
    magasin = compte.peut("magasin.exports")
    informatique = compte.peut("informatique.exports")
    if magasin:
        fichiers += archive_magasin.fichiers(db_magasin, date_debut, date_fin, auteur=auteur, dossier="magasin/")
    if informatique:
        seuil = parametres.entier(db_auth, "seuil_renouvellement_ans")
        fichiers += archive_info.fichiers(db_info, seuil, date_debut, date_fin, auteur=auteur,
                                          dossier="informatique/")
    contenu = zipper("export complet", fichiers, auteur=auteur)
    details = {"fichiers": len(fichiers), "taille_ko": len(contenu) // 1024, "archive": "générale"}
    if magasin:
        journal_magasin.journaliser(db_magasin, compte, "EXPORT_ARCHIVE", details=details)
        db_magasin.commit()
    if informatique:
        journal_info.journaliser(db_info, compte, "EXPORT_ARCHIVE", details=details)
        db_info.commit()
    return piece(contenu, MIME_ZIP, f"export_gtv_gestion_{horodatage()}.zip")
