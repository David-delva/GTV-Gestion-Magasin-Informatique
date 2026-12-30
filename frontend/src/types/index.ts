// Types de l'interface. Les formes viennent du fichier généré api.gen.ts (schéma OpenAPI du backend) :
// un champ renommé côté serveur casse la compilation au lieu de passer inaperçu.
import type * as G from "./api.gen";

export type * from "./api.gen";

// ---------- Comptes et droits ----------
export type Moi = G.MoiOut;
export type Compte = G.CompteOut;
export type Permission =
  | "magasin.lecture"
  | "magasin.exports"
  | "magasin.gestion"
  | "magasin.mouvements"
  | "magasin.emprunteurs"
  | "magasin.inventaire"
  | "magasin.reservations"
  | "magasin.administration"
  | "informatique.lecture"
  | "informatique.exports"
  | "informatique.gestion"
  | "informatique.affectations"
  | "informatique.maintenance"
  | "informatique.inventaire"
  | "informatique.administration"
  | "rh.lecture"
  | "rh.gestion"
  | "rh.planning"
  | "rh.validation"
  | "rh.paiement"
  | "rh.exports"
  | "rh.administration"
  | "admin.tableau_bord"
  | "admin.comptes"
  | "admin.journaux"
  | "admin.parametres"
  | "admin.creer_sauvegarde"
  | "admin.sauvegardes";

export type Secteur = "magasin" | "informatique" | "rh";

// ---------- Magasin ----------
export type EtatMateriel = G.MaterielOut["etat"];
export type EtatMaterielManuel = Exclude<EtatMateriel, "en_pret">;
export type EtatSortie = NonNullable<G.SortieIn["etat_sortie"]>;
export type EtatRetour = G.MagasinRetourIn["etat_retour"];
export type EtatConstate = NonNullable<G.ScanInventaireIn["etat_constate"]>;

export type Categorie = G.CategorieOut;
export type CategoriePayload = G.CategorieIn;
export type Materiel = G.MaterielOut;
export type MaterielPayload = G.MaterielCreate;
export type Mouvement = G.MagasinMouvementOut;
export type SortiePayload = G.SortieIn;
export type RetourPayload = G.MagasinRetourIn;
export type Emprunteur = G.EmprunteurOut;
export type EmprunteurPayload = G.EmprunteurCreate;
export type Dashboard = G.DashboardOut;
export type Rapport = G.RapportOut;
export type ImageMateriel = G.ImageOut;
export type EntreeJournal = G.MagasinJournalOut;
export type ActionJournal = G.MagasinActionJournal;
export type InventaireDetail = G.MagasinInventaireDetail;
export type ScanInventaire = G.ScanInventaireOut;
export type Reservation = G.ReservationOut;
export type ReservationPayload = G.ReservationIn;
export type StatutReservation = G.ReservationOut["statut_calcule"];
export type Disponibilite = G.DisponibiliteOut;
export type Planning = G.PlanningOut;
export type BarrePlanning = G.PlanningBarre;
export type ResultatHonorer = G.HonorerOut;
export type ResultatRecherche = G.RechercheOut;
export type ElementRecherche = G.Resultat;
export type ActionMasseResultat = G.ActionMasseOut;

// ---------- Informatique ----------
export type EtatEquipement = G.EquipementOut["etat"];
export type Equipement = G.EquipementOut;
export type Agent = G.AgentOut;
export type TypeEquipement = G.TypeEquipementOut;
export type Affectation = G.AffectationOut;
export type MouvementInfo = G.InformatiqueMouvementOut;
export type Intervention = G.InterventionOut;
export type StatutIntervention = G.InterventionOut["statut"];
export type PrioriteIntervention = G.InterventionOut["priorite"];
export type TypeIntervention = G.InterventionOut["type"];
export type Logiciel = G.LogicielOut;
export type Installation = G.InstallationOut;
export type PieceJointe = G.PieceJointeOut;
export type InventaireInfo = G.InventaireOut;
export type InventaireInfoDetail = G.InformatiqueInventaireDetail;
export type Pointage = G.PointageOut;

// ---------- Administration ----------
export type Sauvegarde = G.SauvegardeOut;
export type APropos = G.AProposOut;
export type EntreeJournalConsolide = G.AuthJournalOut;
