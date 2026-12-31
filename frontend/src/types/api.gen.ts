// Fichier généré par backend/outils/generer_types_ts.py à partir du schéma OpenAPI. Ne pas modifier.

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AProposOut {
  application: string;
  version: string;
  dossier_donnees: string;
  bases: Record<string, number>;
  versions_schemas: Record<string, number>;
  nb_photos: number;
  nb_pieces_jointes: number;
  nb_documents_rh: number;
  taille_fichiers: number;
  nb_sauvegardes: number;
  derniere_sauvegarde: string | null;
  fichier_journal: string;
  python: string;
  sqlite: string;
  mode: "exe" | "developpement";
}

export interface ActionMasseEquipementIn {
  ids: number[];
  action: "emplacement" | "service" | "type";
  valeur?: string | number | null;
}

export interface ActionMasseMaterielIn {
  ids: number[];
  action: "etat" | "emplacement" | "categorie";
  valeur?: string | number | null;
}

export interface ActionMasseOut {
  modifies: number;
  inchanges: number;
}

export interface AffectationIn {
  agent_id?: number | null;
  service?: string | null;
  emplacement?: string | null;
  motif?: string | null;
}

export interface AffectationOut {
  id: number;
  type: "affectation" | "pret";
  equipement_id: number;
  equipement_identifiant: string;
  equipement_designation: string;
  agent_id: number | null;
  agent_nom: string | null;
  service: string | null;
  emplacement: string | null;
  date_debut: string;
  date_retour_prevue: string | null;
  date_fin: string | null;
  en_cours: boolean;
  en_retard: boolean;
  motif: string | null;
  responsable_nom: string | null;
  cloture_par: string | null;
}

export interface AgentIn {
  nom_complet: string;
  matricule?: string | null;
  service?: string | null;
  fonction?: string | null;
  bureau?: string | null;
  email?: string | null;
  telephone?: string | null;
}

export interface AgentOut {
  id: number;
  nom_complet: string;
  matricule: string | null;
  service: string | null;
  fonction: string | null;
  bureau: string | null;
  email: string | null;
  telephone: string | null;
  actif: boolean;
  nb_equipements: number;
  photo: string | null;
}

export interface AgentRhIn {
  matricule?: string | null;
  poste_id?: number | null;
  service_id?: number | null;
  date_naissance?: string | null;
  date_embauche?: string | null;
  telephone?: string | null;
  email?: string | null;
  adresse?: string | null;
  numero_cnss?: string | null;
  numero_cnamgs?: string | null;
  nom_complet: string;
  statut: "fonctionnaire" | "contractuel" | "pigiste" | "stagiaire" | "a_preciser";
}

export interface AgentRhOut {
  id: number;
  matricule: string | null;
  nom_complet: string;
  statut: "fonctionnaire" | "contractuel" | "pigiste" | "stagiaire" | "a_preciser";
  poste_id: number | null;
  poste_nom: string | null;
  service_id: number | null;
  service_nom: string | null;
  telephone: string | null;
  email: string | null;
  actif: boolean;
  date_embauche: string | null;
  photo: string | null;
  date_naissance: string | null;
  adresse: string | null;
  numero_cnss: string | null;
  numero_cnamgs: string | null;
  date_sortie: string | null;
  motif_sortie: string | null;
  date_retraite: string | null;
  nb_contrats: number;
  nb_documents: number;
}

export interface AgentRhResume {
  id: number;
  matricule: string | null;
  nom_complet: string;
  statut: "fonctionnaire" | "contractuel" | "pigiste" | "stagiaire" | "a_preciser";
  poste_id: number | null;
  poste_nom: string | null;
  service_id: number | null;
  service_nom: string | null;
  telephone: string | null;
  email: string | null;
  actif: boolean;
  date_embauche: string | null;
  photo: string | null;
}

export interface AgentRhUpdate {
  matricule?: string | null;
  poste_id?: number | null;
  service_id?: number | null;
  date_naissance?: string | null;
  date_embauche?: string | null;
  telephone?: string | null;
  email?: string | null;
  adresse?: string | null;
  numero_cnss?: string | null;
  numero_cnamgs?: string | null;
  nom_complet?: string | null;
  statut?: "fonctionnaire" | "contractuel" | "pigiste" | "stagiaire" | "a_preciser" | null;
}

export interface AgentUpdate {
  nom_complet?: string | null;
  matricule?: string | null;
  service?: string | null;
  fonction?: string | null;
  bureau?: string | null;
  email?: string | null;
  telephone?: string | null;
  actif?: boolean | null;
}

export interface AlerteOut {
  niveau: "info" | "attention" | "critique";
  secteur: "magasin" | "informatique" | "rh" | "securite" | "sauvegarde";
  message: string;
}

export interface AnnulationIn {
  motif: string;
}

export interface AnnulationReservationIn {
  motif?: string | null;
}

export interface AuthActionJournal {
  code: string;
  libelle: string;
  secteur: "securite" | "magasin" | "informatique" | "rh";
}

export interface AuthInstallationIn {
  nom_complet: string;
  email: string;
  password: string;
}

export interface AuthJournalOut {
  id: number;
  secteur: "securite" | "magasin" | "informatique" | "rh";
  date: string;
  utilisateur_id: number | null;
  utilisateur_nom: string | null;
  action: string;
  libelle: string;
  entite: string | null;
  entite_id: string | null;
  details: Record<string, unknown> | null;
}

export interface CategorieIn {
  nom: string;
  description?: string | null;
  prefixe?: string | null;
}

export interface CategorieOut {
  id: number;
  nom: string;
  description: string | null;
  prefixe: string | null;
  nb_materiels: number;
}

export interface CategorieSorties {
  categorie: string;
  nb_sorties: number;
}

export interface ClotureInterventionIn {
  resultat: "repare" | "irreparable";
  actions?: string | null;
  diagnostic?: string | null;
  pieces?: string | null;
  cout?: number | null;
}

export interface ClotureInventaireIn {
  mettre_a_jour_emplacements?: boolean;
}

export interface CodeRecuperationOut {
  code_recuperation: string;
  message: string;
}

export interface CompteCreate {
  nom_complet: string;
  email: string;
  service?: string | null;
  telephone?: string | null;
  password: string;
  super_admin?: boolean;
  roles?: RolesSecteurs;
}

export interface CompteLibelle {
  cle: string;
  libelle: string;
  nombre: number;
}

export interface CompteOut {
  id: number;
  email: string;
  nom_complet: string;
  service: string | null;
  telephone: string | null;
  super_admin: boolean;
  actif: boolean;
  doit_changer_mdp: boolean;
  motif_desactivation: string | null;
  roles: RolesSecteurs;
  cree_le: string;
  derniere_connexion: string | null;
}

export interface CompteRhIn {
  nom_complet: string;
  email: string;
  mot_de_passe: string;
  role: "gestionnaire_rh" | "chef_service";
  agent_id?: number | null;
}

export interface CompteRhOut {
  id: number;
  email: string;
  nom_complet: string;
  actif: boolean;
  role: string | null;
  super_admin: boolean;
  gerable: boolean;
  agent_id: number | null;
  agent_nom: string | null;
  services: string[];
  derniere_connexion: string | null;
}

export interface CompteRhUpdate {
  nom_complet?: string | null;
  role?: "gestionnaire_rh" | "chef_service" | null;
  actif?: boolean | null;
}

export interface CompteUpdate {
  nom_complet?: string | null;
  email?: string | null;
  service?: string | null;
  telephone?: string | null;
  super_admin?: boolean | null;
  actif?: boolean | null;
  roles?: RolesSecteurs | null;
}

export interface ConfirmationIn {
  confirmation: string;
}

export interface ConfirmationRhIn {
  confirmation: string;
}

export interface ContratIn {
  type: "cdi" | "cdd" | "stage" | "pige" | "detachement" | "autre";
  date_debut: string;
  date_fin?: string | null;
  reference?: string | null;
  note?: string | null;
}

export interface ContratOut {
  id: number;
  agent_id: number;
  agent_nom: string;
  matricule: string | null;
  service_nom: string | null;
  type: "cdi" | "cdd" | "stage" | "pige" | "detachement" | "autre";
  reference: string | null;
  date_debut: string;
  date_fin: string | null;
  note: string | null;
  etat: "a_venir" | "en_cours" | "echeance" | "expire" | "renouvele";
  jours_restants: number | null;
  remplace_id: number | null;
}

export interface DashboardOut {
  total: number;
  par_etat: Record<string, number>;
  sorties_jour: number;
  retours_jour: number;
  nb_retards: number;
  par_categorie: ParCategorie[];
  derniers_mouvements: MagasinMouvementOut[];
}

export interface DestinationIn {
  destination: string;
}

export interface DirigeantIn {
  nom: string;
  fonction: string;
  epoque: "gabon_television" | "rtg";
  periode: string;
  annee_debut?: number | null;
  note?: string | null;
  en_fonction?: boolean;
  a_confirmer?: boolean;
  agent_id?: number | null;
}

export interface DirigeantOut {
  id: number;
  nom: string;
  fonction: string;
  epoque: "gabon_television" | "rtg";
  periode: string;
  annee_debut: number | null;
  note: string | null;
  en_fonction: boolean;
  a_confirmer: boolean;
  agent_id: number | null;
  agent_nom: string | null;
  agent_photo: string | null;
  photo: string | null;
}

export interface DisponibiliteIn {
  materiel_ids: number[];
  date_debut: string;
  date_fin: string;
  exclure_reservation_id?: number | null;
}

export interface DisponibiliteOut {
  materiel_id: number;
  reference: string;
  designation: string;
  statut: "libre" | "avertissement" | "conflit" | "indisponible";
  message: string | null;
}

export interface DocumentOut {
  id: number;
  agent_id: number;
  agent_nom: string;
  categorie: "cv" | "identite" | "contrat" | "diplome" | "arrete" | "attestation" | "cnss" | "cnamgs" | "justificatif" | "autre";
  titre: string;
  nom_original: string;
  type_mime: string;
  taille: number;
  date_expiration: string | null;
  etat: "sans_echeance" | "valide" | "echeance" | "expire";
  jours_restants: number | null;
  ajoute_le: string;
  ajoute_par: string | null;
}

export interface DocumentUpdate {
  titre?: string | null;
  categorie?: "cv" | "identite" | "contrat" | "diplome" | "arrete" | "attestation" | "cnss" | "cnamgs" | "justificatif" | "autre" | null;
  date_expiration?: string | null;
}

export interface ElementCorbeille {
  type: "agent" | "contrat" | "document" | "dirigeant";
  id: number;
  libelle: string;
  detail: string | null;
  supprime_le: string;
  supprime_par: string | null;
}

export interface EmprunteurCreate {
  nom_complet: string;
  service?: string | null;
  email?: string | null;
  telephone?: string | null;
  actif?: boolean;
}

export interface EmprunteurOut {
  id: number;
  nom_complet: string;
  service: string | null;
  email: string | null;
  telephone: string | null;
  actif: boolean;
  photo: string | null;
}

export interface EmprunteurUpdate {
  nom_complet?: string | null;
  service?: string | null;
  email?: string | null;
  telephone?: string | null;
  actif?: boolean | null;
}

export interface EquipementAlerte {
  id: number;
  identifiant: string;
  designation: string;
  service: string | null;
  agent_nom: string | null;
  date: string | null;
  detail: string;
}

export interface EquipementCreate {
  marque?: string | null;
  modele?: string | null;
  numero_serie?: string | null;
  configuration?: string | null;
  date_acquisition?: string | null;
  fournisseur?: string | null;
  valeur_achat?: number | null;
  fin_garantie?: string | null;
  emplacement?: string | null;
  service?: string | null;
  observations?: string | null;
  type_id: number;
  identifiant?: string | null;
  code_barre?: string | null;
}

export interface EquipementOut {
  id: number;
  identifiant: string;
  code_barre: string | null;
  type_id: number;
  type_nom: string;
  marque: string | null;
  modele: string | null;
  designation: string;
  numero_serie: string | null;
  configuration: string | null;
  date_acquisition: string | null;
  fournisseur: string | null;
  valeur_achat: number | null;
  fin_garantie: string | null;
  garantie_active: boolean | null;
  age_annees: number | null;
  etat: "en_service" | "en_stock" | "en_pret" | "en_maintenance" | "reforme";
  emplacement: string | null;
  service: string | null;
  agent_id: number | null;
  agent_nom: string | null;
  observations: string | null;
  cree_le: string;
  modifie_le: string;
}

export interface EquipementUpdate {
  marque?: string | null;
  modele?: string | null;
  numero_serie?: string | null;
  configuration?: string | null;
  date_acquisition?: string | null;
  fournisseur?: string | null;
  valeur_achat?: number | null;
  fin_garantie?: string | null;
  emplacement?: string | null;
  service?: string | null;
  observations?: string | null;
  type_id?: number | null;
  identifiant?: string | null;
}

export interface ErreurLigne {
  materiel_id: number;
  reference: string;
  message: string;
}

export interface EtatCopieExterne {
  destination: string;
  date: string | null;
  ok: boolean | null;
  message: string | null;
}

export interface EtatInstallationOut {
  installe: boolean;
  gtvstock_detecte: string | null;
  magasin_vide: boolean;
  version: string;
}

export interface EtatSauvegardesOut {
  sauvegardes: SauvegardeOut[];
  derniere: string | null;
  derniere_auto: string | null;
  derniere_auto_ok: boolean | null;
  derniere_auto_message: string | null;
  copie_externe: EtatCopieExterne;
  alerte: string | null;
}

export interface EvenementOut {
  id: number;
  date: string;
  type: string;
  avant: string | null;
  apres: string | null;
  auteur: string | null;
}

export interface Groupe {
  type: string;
  libelle: string;
  items: Resultat[];
}

export interface GtvStockDetecteOut {
  gtvstock_detecte: string | null;
  magasin_vide: boolean;
}

export interface HonorerIn {
  etat_sortie?: "neuf" | "bon" | "usage";
  materiel_ids?: number[] | null;
}

export interface HonorerOut {
  reservation: ReservationOut;
  mouvements: number[];
  erreurs: ErreurLigne[];
}

export interface ImageOut {
  nom: string;
  taille: number;
  ajoute_le: string;
}

export interface IndicateursInformatique {
  total: number;
  en_service: number;
  en_stock: number;
  en_pret: number;
  en_maintenance: number;
  interventions_ouvertes: number;
  interventions_urgentes: number;
  garanties_a_echeance: number;
  a_renouveler: number;
  licences_a_echeance: number;
  licences_depassees: number;
  prets_en_retard: number;
}

export interface IndicateursMagasin {
  total: number;
  disponibles: number;
  en_pret: number;
  en_reparation: number;
  hors_service: number;
  retards: number;
  sorties_jour: number;
}

export interface IndicateursSecurite {
  comptes_actifs: number;
  comptes_inactifs: number;
  comptes_mdp_a_changer: number;
  sessions_ouvertes: number;
  echecs_24h: number;
  blocages_24h: number;
  identifiants_bloques: number;
  horloge_alerte: Record<string, string> | null;
}

export interface InformatiqueActionJournal {
  code: string;
  libelle: string;
}

export interface InformatiqueInstallationIn {
  equipement_id: number;
}

export interface InformatiqueInventaireDetail {
  id: number;
  reference: string;
  statut: "ouvert" | "cloture";
  debut: string;
  fin: string | null;
  ouvert_par: string | null;
  cloture_par: string | null;
  remarque: string | null;
  nb_attendus: number;
  nb_presents: number;
  nb_manquants: number;
  nb_emplacements_differents: number;
  nb_doublons: number;
  pointages: PointageOut[];
  manquants: PointageOut[];
}

export interface InformatiqueJournalOut {
  id: number;
  date: string;
  utilisateur_id: number | null;
  utilisateur_nom: string | null;
  action: string;
  libelle: string;
  entite: string | null;
  entite_id: string | null;
  details: Record<string, unknown> | null;
}

export interface InformatiqueMouvementOut {
  id: number;
  equipement_id: number;
  equipement_identifiant: string;
  type: string;
  libelle: string;
  date: string;
  etat_avant: string | null;
  etat_apres: string | null;
  agent_nom: string | null;
  service: string | null;
  emplacement: string | null;
  motif: string | null;
  operateur_nom: string | null;
}

export interface InformatiqueRetourIn {
  type?: "retour" | "mise_en_reserve";
  emplacement?: string | null;
  motif?: string | null;
}

export interface InstallationOut {
  id: number;
  logiciel_id: number;
  logiciel_nom: string;
  logiciel_version: string | null;
  equipement_id: number;
  equipement_identifiant: string;
  date_installation: string;
  installe_par: string | null;
}

export interface InterventionCreate {
  equipement_id: number;
  type?: "panne" | "preventive" | "installation" | "autre";
  priorite?: "basse" | "normale" | "haute" | "urgente";
  description: string;
  demandeur?: string | null;
  immobiliser?: boolean;
}

export interface InterventionOut {
  id: number;
  numero: string;
  equipement_id: number;
  equipement_identifiant: string;
  equipement_designation: string;
  type: "panne" | "preventive" | "installation" | "autre";
  priorite: "basse" | "normale" | "haute" | "urgente";
  statut: "ouverte" | "en_cours" | "en_attente_pieces" | "terminee" | "annulee";
  date_demande: string;
  demandeur: string | null;
  description: string;
  diagnostic: string | null;
  actions: string | null;
  pieces: string | null;
  technicien_nom: string | null;
  prestataire: string | null;
  date_debut: string | null;
  date_fin: string | null;
  duree_heures: number | null;
  cout: number | null;
  immobilise: boolean;
  resultat: string | null;
  cree_par: string | null;
}

export interface InterventionUpdate {
  statut?: "ouverte" | "en_cours" | "en_attente_pieces" | null;
  priorite?: "basse" | "normale" | "haute" | "urgente" | null;
  diagnostic?: string | null;
  actions?: string | null;
  pieces?: string | null;
  technicien_nom?: string | null;
  prestataire?: string | null;
  cout?: number | null;
}

export interface InventaireDebutIn {
  remarque?: string | null;
}

export interface InventaireIn {
  remarque?: string | null;
}

export interface InventaireOut {
  id: number;
  reference: string;
  statut: "ouvert" | "cloture";
  debut: string;
  fin: string | null;
  ouvert_par: string | null;
  cloture_par: string | null;
  remarque: string | null;
  nb_attendus: number;
  nb_presents: number;
  nb_manquants: number;
  nb_emplacements_differents: number;
  nb_doublons: number;
}

export interface InventaireResume {
  reference_session: string;
  debut: string;
  fin: string | null;
  observateur: string | null;
  cloture: boolean;
  nb_attendus: number;
  nb_presents: number;
  nb_manquants: number;
  nb_en_pret: number;
  nb_ecarts: number;
}

export interface LienAgentIn {
  agent_id: number | null;
}

export interface LigneInventaire {
  materiel_id: number;
  reference: string;
  designation: string;
  code_barre: string | null;
  categorie_nom: string | null;
  etat_attendu: string;
  present: boolean | null;
  etat_constate: string | null;
  date: string | null;
  remarque: string | null;
  ecart: boolean;
}

export interface LogicielIn {
  nom: string;
  editeur?: string | null;
  version?: string | null;
  type_licence?: "perpetuelle" | "abonnement" | "oem" | "libre" | "autre";
  reference_licence?: string | null;
  nb_licences?: number | null;
  date_acquisition?: string | null;
  date_expiration?: string | null;
  fournisseur?: string | null;
  cout?: number | null;
  observations?: string | null;
}

export interface LogicielOut {
  id: number;
  nom: string;
  editeur: string | null;
  version: string | null;
  type_licence: "perpetuelle" | "abonnement" | "oem" | "libre" | "autre";
  reference_licence: string | null;
  nb_licences: number | null;
  nb_installations: number;
  depassement: boolean;
  date_acquisition: string | null;
  date_expiration: string | null;
  expire_bientot: boolean;
  expire: boolean;
  fournisseur: string | null;
  cout: number | null;
  observations: string | null;
  actif: boolean;
}

export interface LogicielUpdate {
  nom?: string | null;
  editeur?: string | null;
  version?: string | null;
  type_licence?: "perpetuelle" | "abonnement" | "oem" | "libre" | "autre" | null;
  reference_licence?: string | null;
  nb_licences?: number | null;
  date_acquisition?: string | null;
  date_expiration?: string | null;
  fournisseur?: string | null;
  cout?: number | null;
  observations?: string | null;
  actif?: boolean | null;
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface MagasinActionJournal {
  code: string;
  libelle: string;
}

export interface MagasinInventaireDetail {
  reference_session: string;
  debut: string;
  fin: string | null;
  observateur: string | null;
  cloture: boolean;
  nb_attendus: number;
  nb_presents: number;
  nb_manquants: number;
  nb_en_pret: number;
  nb_ecarts: number;
  lignes: LigneInventaire[];
}

export interface MagasinJournalOut {
  id: number;
  date: string;
  utilisateur_id: number | null;
  utilisateur_nom: string | null;
  action: string;
  libelle: string;
  entite: string | null;
  entite_id: string | null;
  details: Record<string, unknown> | null;
}

export interface MagasinMouvementOut {
  id: number;
  materiel_id: number;
  materiel_reference: string;
  materiel_designation: string;
  materiel_code_barre: string | null;
  emprunteur_id: number;
  emprunteur_nom: string;
  emprunteur_service: string | null;
  emprunteur_telephone: string | null;
  type_mouvement: "SORTIE" | "ENTREE";
  date_mouvement: string;
  motif: string | null;
  etat_sortie: string | null;
  etat_retour: string | null;
  date_retour_prevue: string | null;
  date_retour_effective: string | null;
  remarque: string | null;
  valide_par: string | null;
  en_cours: boolean;
  en_retard: boolean;
}

export interface MagasinRetourIn {
  etat_retour: "bon" | "endommage" | "panne";
  remarque?: string | null;
}

export interface MaterielCreate {
  reference?: string | null;
  designation: string;
  categorie_id?: number | null;
  code_barre?: string | null;
  etat?: "disponible" | "en_reparation" | "hors_service";
  date_achat?: string | null;
  valeur_achat?: number | null;
  marque?: string | null;
  modele?: string | null;
  numero_serie?: string | null;
  emplacement?: string | null;
  notes?: string | null;
}

export interface MaterielDetail {
  id: number;
  code_barre: string | null;
  reference: string;
  designation: string;
  categorie_id: number | null;
  categorie_nom: string | null;
  etat: "disponible" | "en_pret" | "en_reparation" | "hors_service";
  date_achat: string | null;
  valeur_achat: number | null;
  marque: string | null;
  modele: string | null;
  numero_serie: string | null;
  emplacement: string | null;
  notes: string | null;
  created_at: string;
  mouvement_en_cours: MagasinMouvementOut | null;
  derniers_mouvements: MagasinMouvementOut[];
}

export interface MaterielOut {
  id: number;
  code_barre: string | null;
  reference: string;
  designation: string;
  categorie_id: number | null;
  categorie_nom: string | null;
  etat: "disponible" | "en_pret" | "en_reparation" | "hors_service";
  date_achat: string | null;
  valeur_achat: number | null;
  marque: string | null;
  modele: string | null;
  numero_serie: string | null;
  emplacement: string | null;
  notes: string | null;
  created_at: string;
}

export interface MaterielUpdate {
  reference?: string | null;
  designation?: string | null;
  categorie_id?: number | null;
  code_barre?: string | null;
  etat?: "disponible" | "en_reparation" | "hors_service" | null;
  date_achat?: string | null;
  valeur_achat?: number | null;
  marque?: string | null;
  modele?: string | null;
  numero_serie?: string | null;
  emplacement?: string | null;
  notes?: string | null;
}

export interface MatriceOut {
  permissions: Record<string, string>;
  secteurs: Record<string, RoleOut[]>;
}

export interface MembreEquipe {
  id: number;
  nom_complet: string;
  poste_nom: string | null;
  statut: "fonctionnaire" | "contractuel" | "pigiste" | "stagiaire" | "a_preciser";
  telephone: string | null;
  service_nom: string | null;
}

export interface MoiOut {
  id: number;
  email: string;
  nom_complet: string;
  service: string | null;
  telephone: string | null;
  super_admin: boolean;
  actif: boolean;
  doit_changer_mdp: boolean;
  motif_desactivation: string | null;
  roles: RolesSecteurs;
  cree_le: string;
  derniere_connexion: string | null;
  permissions: string[];
  inactivite_minutes: number;
}

export interface MonMotDePasseIn {
  ancien_mot_de_passe: string;
  nouveau_mot_de_passe: string;
}

export interface MotDePasseProvisoireIn {
  nouveau_mot_de_passe: string;
}

export interface ParCategorie {
  categorie_id: number | null;
  categorie: string;
  total: number;
  disponible: number;
  en_pret: number;
}

export interface ParametresIn {
  inactivite_minutes?: number | null;
  verrou_echecs?: number | null;
  verrou_fenetre_minutes?: number | null;
  verrou_duree_minutes?: number | null;
  sauvegarde_auto?: boolean | null;
  sauvegarde_intervalle_heures?: number | null;
  sauvegarde_retention?: number | null;
  destination_externe?: string | null;
  seuil_renouvellement_ans?: number | null;
  nom_organisation?: string | null;
}

export interface ParametresOut {
  inactivite_minutes: number;
  verrou_echecs: number;
  verrou_fenetre_minutes: number;
  verrou_duree_minutes: number;
  sauvegarde_auto: boolean;
  sauvegarde_intervalle_heures: number;
  sauvegarde_retention: number;
  destination_externe: string;
  seuil_renouvellement_ans: number;
  nom_organisation: string;
}

export interface PieceJointeOut {
  id: number;
  entite: "equipement" | "intervention";
  entite_id: number;
  nom_original: string;
  type_mime: string;
  taille: number;
  ajoute_le: string;
  ajoute_par: string | null;
}

export interface PlanningBarre {
  type: "reservation" | "pret";
  materiel_id: number;
  debut: string;
  fin: string;
  libelle: string;
  detail: string | null;
  reservation_id: number | null;
  mouvement_id: number | null;
  statut: string;
  en_retard: boolean;
}

export interface PlanningMateriel {
  id: number;
  reference: string;
  designation: string;
  categorie: string | null;
  etat: string;
}

export interface PlanningOut {
  du: string;
  au: string;
  materiels: PlanningMateriel[];
  barres: PlanningBarre[];
  total_materiels: number;
}

export interface PointageOut {
  equipement_id: number;
  identifiant: string;
  designation: string;
  etat: "en_service" | "en_stock" | "en_pret" | "en_maintenance" | "reforme";
  present: boolean;
  date: string;
  emplacement_attendu: string | null;
  emplacement_constate: string | null;
  emplacement_different: boolean;
  nb_scans: number;
  observateur: string | null;
}

export interface PosteIn {
  nom: string;
  actif?: boolean;
}

export interface PosteOut {
  id: number;
  nom: string;
  actif: boolean;
  nb_agents: number;
}

export interface PosteUpdate {
  nom?: string | null;
  actif?: boolean | null;
}

export interface PretIn {
  agent_id: number;
  date_retour_prevue: string;
  emplacement?: string | null;
  motif?: string | null;
}

export interface RapportImport {
  source: string;
  date: string;
  ok: boolean;
  message: string;
  compteurs_source: Record<string, number>;
  compteurs_importes: Record<string, number>;
  controles: string[];
  ecarts: string[];
  avertissements: string[];
  comptes_importes: string[];
  comptes_desactives: string[];
  fichier_rapport: string | null;
}

export interface RapportInfo {
  date_debut: string | null;
  date_fin: string | null;
  nb_interventions: number;
  nb_interventions_terminees: number;
  duree_moyenne_heures: number | null;
  cout_total: number;
  pannes_par_type: CompteLibelle[];
  equipements_plus_en_panne: CompteLibelle[];
  mouvements_par_type: CompteLibelle[];
  valeur_parc: number;
}

export interface RapportOut {
  date_debut: string;
  date_fin: string;
  nb_sorties: number;
  nb_retours: number;
  nb_retards: number;
  duree_moyenne_heures: number | null;
  top_materiels: TopMateriel[];
  top_emprunteurs: TopEmprunteur[];
  par_categorie: CategorieSorties[];
}

export interface RechercheOut {
  q: string;
  groupes: Groupe[];
  exact: Resultat | null;
}

export interface RecuperationIn {
  email: string;
  code: string;
  nouveau_mot_de_passe: string;
}

export interface ReferenceOut {
  reference: string;
  prefixe: string;
}

export interface ReformeIn {
  motif: string;
}

export interface ReglagesRh {
  age_retraite: number;
}

export interface Repartition {
  libelle: string;
  nombre: number;
}

export interface ReservationIn {
  emprunteur_id: number;
  motif: string;
  date_debut: string;
  date_fin: string;
  materiel_ids: number[];
  remarque?: string | null;
}

export interface ReservationLigneOut {
  id: number;
  materiel_id: number;
  reference: string;
  designation: string;
  categorie: string | null;
  emplacement: string | null;
  etat: string;
  code_barre: string | null;
  mouvement_id: number | null;
}

export interface ReservationOut {
  id: number;
  numero: string;
  emprunteur_id: number;
  emprunteur_nom: string;
  emprunteur_service: string | null;
  emprunteur_telephone: string | null;
  motif: string;
  date_debut: string;
  date_fin: string;
  statut: "confirmee" | "honoree" | "annulee";
  statut_calcule: "confirmee" | "honoree" | "annulee" | "non_honoree";
  remarque: string | null;
  cree_par: string | null;
  created_at: string;
  annulee_par: string | null;
  motif_annulation: string | null;
  lignes: ReservationLigneOut[];
  nb_lignes: number;
  nb_sorties: number;
  avertissements: string[];
}

export interface Resultat {
  type: string;
  id: number;
  titre: string;
  sous_titre: string | null;
  badge: string | null;
}

export interface ResultatRestauration {
  message: string;
  sauvegarde_de_securite: string;
  controles: string[];
}

export interface RetraiteOut {
  id: number;
  nom_complet: string;
  matricule: string | null;
  service_nom: string | null;
  date_retraite: string;
  jours_restants: number;
}

export interface RhActionJournal {
  code: string;
  libelle: string;
}

export interface RhJournalOut {
  id: number;
  date: string;
  utilisateur_id: number | null;
  utilisateur_nom: string | null;
  action: string;
  libelle: string;
  entite: string | null;
  entite_id: string | null;
  details: Record<string, unknown> | null;
}

export interface RoleOut {
  code: string;
  libelle: string;
  permissions: string[];
}

export interface RolesSecteurs {
  magasin: string | null;
  informatique: string | null;
  rh: string | null;
}

export interface SauvegardeOut {
  nom: string;
  taille: number;
  date: string;
  type: "auto" | "manuelle" | "securite";
  automatique: boolean;
  version: string | null;
  compteurs: Record<string, number>;
  copie_externe: boolean | null;
}

export interface ScanIn {
  code: string;
  emplacement_constate?: string | null;
  remarque?: string | null;
}

export interface ScanInventaireIn {
  code_barre: string;
  etat_constate?: "bon" | "usage" | "endommage" | "panne";
  remarque?: string | null;
}

export interface ScanInventaireOut {
  deja_scanne: boolean;
  message: string;
  ligne: LigneInventaire;
  resume: InventaireResume;
}

export interface ScanOut {
  pointage: PointageOut;
  doublon: boolean;
  message: string;
}

export interface ServiceIn {
  nom: string;
  chef_agent_id?: number | null;
  actif?: boolean;
}

export interface ServiceOut {
  id: number;
  nom: string;
  chef_agent_id: number | null;
  chef_nom: string | null;
  actif: boolean;
  nb_agents: number;
}

export interface ServiceUpdate {
  nom?: string | null;
  chef_agent_id?: number | null;
  actif?: boolean | null;
}

export interface SessionOut {
  access_token: string;
  token_type: string;
  user: MoiOut;
}

export interface SortieAgentIn {
  date_sortie: string;
  motif: string;
}

export interface SortieIn {
  materiel_id: number;
  emprunteur_id: number;
  motif: string;
  date_retour_prevue: string;
  date_sortie?: string | null;
  etat_sortie?: "neuf" | "bon" | "usage";
  remarque?: string | null;
}

export interface SourceDetecteeIn {
  confirmation: boolean;
}

export interface TableauBordGeneral {
  magasin: IndicateursMagasin;
  informatique: IndicateursInformatique;
  securite: IndicateursSecurite;
  sauvegardes: EtatSauvegardesOut;
  alertes: AlerteOut[];
}

export interface TableauBordInfo {
  total: number;
  par_etat: Record<string, number>;
  par_type: CompteLibelle[];
  par_service: CompteLibelle[];
  interventions_ouvertes: number;
  interventions_urgentes: number;
  prets_en_retard: number;
  garanties_a_echeance: EquipementAlerte[];
  a_renouveler: EquipementAlerte[];
  licences_a_echeance: number;
  licences_depassees: number;
  seuil_renouvellement_ans: number;
}

export interface TableauBordRh {
  perimetre: "tout" | "service";
  services: string[];
  effectif: number;
  par_statut: Repartition[];
  par_service: Repartition[];
  nb_contrats_expires: number;
  nb_contrats_echeance: number;
  contrats: ContratOut[];
  nb_documents_echeance: number;
  documents: DocumentOut[];
  nb_retraites: number;
  retraites: RetraiteOut[];
  equipe: MembreEquipe[];
}

export interface TopEmprunteur {
  emprunteur_id: number;
  nom_complet: string;
  service: string | null;
  nb_sorties: number;
}

export interface TopMateriel {
  materiel_id: number;
  reference: string;
  designation: string;
  nb_sorties: number;
}

export interface TypeEquipementIn {
  nom: string;
  prefixe?: string | null;
  description?: string | null;
  actif?: boolean;
}

export interface TypeEquipementOut {
  id: number;
  nom: string;
  prefixe: string;
  description: string | null;
  actif: boolean;
  nb_equipements: number;
}

export interface TypeEquipementUpdate {
  nom?: string | null;
  prefixe?: string | null;
  description?: string | null;
  actif?: boolean | null;
}
