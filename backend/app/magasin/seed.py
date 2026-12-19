"""Base Magasin : catégories d'origine (automatique) et données de démonstration (développement)."""
from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bases import utcnow
from app.magasin.models import Categorie, Emprunteur, Materiel, Mouvement

logger = logging.getLogger("gtvgestion")

CATEGORIES: list[tuple[str, str]] = [
    ("Caméras & optiques", "Caméras, objectifs, accessoires de prise de vue"),
    ("Son & micros", "Micros HF, micros main, perches, enregistreurs"),
    ("Éclairage", "Projecteurs LED, panneaux, pieds lumière"),
    ("Vidéo & régie", "Mélangeurs, moniteurs, enregistreurs vidéo"),
    ("Informatique & stockage", "Ordinateurs, disques, cartes mémoire"),
    ("Machinerie & plateau", "Trépieds, travellings, échelles, praticables"),
    ("Outillage & maintenance", "Outils, kits de réparation"),
    ("Transport & flight cases", "Valises, flight cases, sacs de transport"),
    ("Consommables", "Piles, gaffer, câbles jetables"),
]

# (référence, désignation, catégorie, code-barre, valeur FCFA, âge en jours)
MATERIELS_DEMO: list[tuple[str, str, str, str, int, int]] = [
    ("GTV-CAM-001", "Caméra Sony FX6 plein format", "Caméras & optiques", "3700000000011", 4_500_000, 400),
    ("GTV-CAM-002", "Caméscope Sony PXW-Z190", "Caméras & optiques", "3700000000028", 2_800_000, 700),
    ("GTV-MAC-001", "Trépied vidéo Sachtler Flowtech 75", "Machinerie & plateau", "3700000000035", 1_200_000, 900),
    ("GTV-SON-001", "Kit HF Sennheiser EW 112P G4", "Son & micros", "3700000000042", 450_000, 500),
    ("GTV-SON-002", "Micro main Shure SM58", "Son & micros", "3700000000059", 75_000, 1200),
    ("GTV-SON-003", "Perche Rode Boompole Pro", "Son & micros", "3700000000066", 160_000, 600),
    ("GTV-ECL-001", "Projecteur Aputure LS 600d Pro", "Éclairage", "3700000000073", 1_100_000, 300),
    ("GTV-ECL-002", "Panneau LED Nanlite Compac 100B", "Éclairage", "3700000000080", 350_000, 450),
    ("GTV-SON-004", "Console de mixage Yamaha MG12XU", "Son & micros", "3700000000097", 260_000, 1000),
    ("GTV-VID-001", "Mélangeur Blackmagic ATEM Mini Extreme", "Vidéo & régie", "3700000000103", 850_000, 350),
    ("GTV-VID-002", "Moniteur-enregistreur Atomos Ninja V", "Vidéo & régie", "3700000000110", 450_000, 380),
    ("GTV-INF-001", "SSD portable Samsung T7 1 To", "Informatique & stockage", "3700000000127", 95_000, 200),
    ("GTV-TRA-001", "Flight case caméra renforcé", "Transport & flight cases", "3700000000134", 300_000, 800),
    ("GTV-OUT-001", "Kit outils de maintenance électronique", "Outillage & maintenance", "3700000000141", 120_000, 1100),
    ("GTV-MAC-002", "Échelle aluminium 3 plans 3 m", "Machinerie & plateau", "3700000000158", 180_000, 1500),
]

EMPRUNTEURS_DEMO: list[tuple[str, str, str]] = [
    ("Jean-Pierre Mba Obame", "Rédaction", "+241 77 10 20 30"),
    ("Sylvie Nzé Ondo", "Rédaction", "+241 66 21 31 41"),
    ("Arnaud Moussavou Koumba", "Production", "+241 74 32 42 52"),
    ("Clarisse Mintsa Ella", "Production", "+241 62 43 53 63"),
    ("Brice Ndong Nguema", "Technique", "+241 77 54 64 74"),
    ("Prisca Boussougou Mabika", "Rédaction", "+241 66 65 75 85"),
    ("Hervé Ondo Mengue", "Technique", "+241 74 76 86 96"),
    ("Nadège Ogandaga Ibinga", "Production", "+241 62 87 97 07"),
    ("Fabrice Nguema Essono", "Technique", "+241 77 98 08 18"),
    ("Rachel Mouketou Dibady", "Rédaction", "+241 66 09 19 29"),
]


def seed_minimal(db: Session) -> None:
    """Crée les 9 catégories d'origine (avec leurs préfixes) si elles n'existent pas."""
    from app.magasin.services.references import PREFIXES_DEFAUT, completer_prefixes

    if db.scalar(select(Categorie.id).limit(1)) is None:
        for nom, description in CATEGORIES:
            db.add(Categorie(nom=nom, description=description, prefixe=PREFIXES_DEFAUT.get(nom)))
        db.commit()
    completer_prefixes(db)


def seed_demo(db: Session) -> None:
    """Ajoute des données de démonstration (matériels, comptes, emprunteurs, mouvements)."""
    seed_minimal(db)
    categories = {c.nom: c.id for c in db.scalars(select(Categorie))}

    refs_existantes = set(db.scalars(select(Materiel.reference)))
    aujourd_hui = date.today()
    for ref, designation, cat, code, valeur, age in MATERIELS_DEMO:
        if ref in refs_existantes:
            continue
        db.add(
            Materiel(
                reference=ref,
                designation=designation,
                categorie_id=categories.get(cat),
                code_barre=code,
                valeur_achat=valeur,
                date_achat=aujourd_hui - timedelta(days=age),
                etat="disponible",
            )
        )

    noms_existants = set(db.scalars(select(Emprunteur.nom_complet)))
    for nom, service, tel in EMPRUNTEURS_DEMO:
        if nom not in noms_existants:
            db.add(Emprunteur(nom_complet=nom, service=service, telephone=tel))
    db.commit()

    _seed_mouvements_demo(db)


def _seed_mouvements_demo(db: Session) -> None:
    """3 mouvements à dates relatives : 1 en cours, 1 en retard (prévu hier), 1 clôturé en bon état."""
    def materiel(ref: str) -> Materiel:
        m = db.scalar(select(Materiel).where(Materiel.reference == ref))
        assert m is not None
        return m

    def emprunteur(nom: str) -> Emprunteur:
        u = db.scalar(select(Emprunteur).where(Emprunteur.nom_complet == nom))
        assert u is not None
        return u

    cam, hf, ssd = materiel("GTV-CAM-002"), materiel("GTV-SON-001"), materiel("GTV-INF-001")
    if db.scalar(select(Mouvement.id).where(Mouvement.materiel_id.in_([cam.id, hf.id, ssd.id])).limit(1)):
        return  # déjà initialisé

    maintenant = utcnow()
    valideur = "Magasinier GTV"

    # 1) Prêt en cours (retour prévu demain)
    if cam.etat == "disponible":
        db.add(
            Mouvement(
                materiel_id=cam.id,
                emprunteur_id=emprunteur("Jean-Pierre Mba Obame").id,
                type_mouvement="SORTIE",
                date_mouvement=maintenant - timedelta(hours=3),
                motif="Reportage journal de 20h, Assemblée nationale",
                etat_sortie="bon",
                date_retour_prevue=maintenant + timedelta(days=1),
                valide_par=valideur,
            )
        )
        cam.etat = "en_pret"

    # 2) Prêt EN RETARD (retour prévu hier)
    if hf.etat == "disponible":
        db.add(
            Mouvement(
                materiel_id=hf.id,
                emprunteur_id=emprunteur("Arnaud Moussavou Koumba").id,
                type_mouvement="SORTIE",
                date_mouvement=maintenant - timedelta(days=3),
                motif="Tournage émission culturelle à Lambaréné",
                etat_sortie="bon",
                date_retour_prevue=maintenant - timedelta(days=1),
                valide_par=valideur,
            )
        )
        hf.etat = "en_pret"

    # 3) Prêt clôturé, retour en bon état
    db.add(
        Mouvement(
            materiel_id=ssd.id,
            emprunteur_id=emprunteur("Brice Ndong Nguema").id,
            type_mouvement="SORTIE",
            date_mouvement=maintenant - timedelta(days=5),
            motif="Sauvegarde des rushes du direct",
            etat_sortie="neuf",
            date_retour_prevue=maintenant - timedelta(days=4),
            date_retour_effective=maintenant - timedelta(days=4, hours=2),
            etat_retour="bon",
            remarque="RAS",
            valide_par=valideur,
        )
    )
    db.commit()
