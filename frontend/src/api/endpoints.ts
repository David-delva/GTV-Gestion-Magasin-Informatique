import { api } from "./client";
import type {
  APropos,
  ActionJournal,
  ActionMasseResultat,
  AuthActionJournal,
  Categorie,
  CategoriePayload,
  CodeRecuperationOut,
  Compte,
  CompteCreate,
  CompteUpdate,
  Dashboard,
  Disponibilite,
  Emprunteur,
  EmprunteurPayload,
  EmprunteurUpdate,
  EntreeJournal,
  EntreeJournalConsolide,
  EtatConstate,
  EtatInstallationOut,
  GtvStockDetecteOut,
  EtatMateriel,
  EtatSauvegardesOut,
  ImageMateriel,
  InventaireDetail,
  InventaireResume,
  Materiel,
  MaterielDetail,
  MaterielPayload,
  MaterielUpdate,
  MatriceOut,
  Moi,
  Mouvement,
  Page,
  Planning,
  ParametresIn,
  ParametresOut,
  Rapport,
  RapportImport,
  Reservation,
  ReservationPayload,
  ResultatHonorer,
  ResultatRecherche,
  ResultatRestauration,
  RetourPayload,
  Sauvegarde,
  ScanInventaire,
  SessionOut,
  SortiePayload,
  TableauBordGeneral,
} from "@/types";

export type Params = Record<string, string | number | boolean | undefined | null>;

export function nettoyer(params: Params): Params {
  const resultat: Params = {};
  for (const [cle, valeur] of Object.entries(params)) {
    if (valeur !== undefined && valeur !== null && valeur !== "") resultat[cle] = valeur;
  }
  return resultat;
}

const LONG = 600_000; // sauvegardes, restaurations et imports : plusieurs minutes possibles

// ======================================================================= Authentification
export const authApi = {
  etatInstallation: async () => (await api.get<EtatInstallationOut>("/auth/etat-installation")).data,
  gtvstockDetecte: async () => (await api.get<GtvStockDetecteOut>("/auth/gtvstock-detecte")).data,
  installer: async (nom_complet: string, email: string, password: string) =>
    (await api.post<CodeRecuperationOut>("/auth/installation", { nom_complet, email, password })).data,
  importerGtvStockAssistant: async () =>
    (await api.post<RapportImport>("/auth/installation/import-gtvstock", { confirmation: true }, { timeout: LONG })).data,
  importerGtvStockAssistantFichier: async (fichier: File) =>
    (
      await api.post<RapportImport>("/auth/installation/import-gtvstock-fichier", fichier, {
        headers: { "Content-Type": "application/zip" },
        timeout: LONG,
      })
    ).data,
  login: async (email: string, password: string) =>
    (await api.post<SessionOut>("/auth/login", { email, password })).data,
  /** Jeton passé explicitement : l'interface l'efface aussitôt, avant que l'intercepteur ne s'exécute. */
  logout: async (jeton: string) => {
    await api.post("/auth/logout", undefined, { headers: { Authorization: `Bearer ${jeton}` } });
  },
  me: async () => (await api.get<Moi>("/auth/me")).data,
  activite: async () => {
    await api.post("/auth/activite");
  },
  changerMonMotDePasse: async (ancien: string, nouveau: string) =>
    (await api.put<Moi>("/auth/mot-de-passe", { ancien_mot_de_passe: ancien, nouveau_mot_de_passe: nouveau })).data,
  recuperation: async (email: string, code: string, nouveau: string) =>
    (
      await api.post<CodeRecuperationOut>("/auth/recuperation", {
        email,
        code,
        nouveau_mot_de_passe: nouveau,
      })
    ).data,
  nouveauCodeRecuperation: async () => (await api.post<CodeRecuperationOut>("/auth/code-recuperation")).data,
};

// ======================================================================= Magasin
export const categoriesApi = {
  lister: async () => (await api.get<Categorie[]>("/magasin/categories")).data,
  creer: async (data: CategoriePayload) => (await api.post<Categorie>("/magasin/categories", data)).data,
  modifier: async (id: number, data: CategoriePayload) =>
    (await api.put<Categorie>(`/magasin/categories/${id}`, data)).data,
  supprimer: async (id: number) => {
    await api.delete(`/magasin/categories/${id}`);
  },
};

export interface FiltresMateriels {
  q?: string;
  categorie_id?: number | null;
  etat?: EtatMateriel | "";
  tri?: string;
  page?: number;
  page_size?: number;
}

export const materielsApi = {
  lister: async (f: FiltresMateriels) =>
    (await api.get<Page<Materiel>>("/magasin/materiels", { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<MaterielDetail>(`/magasin/materiels/${id}`)).data,
  parCode: async (code: string) =>
    (await api.get<Materiel>(`/magasin/materiels/by-code/${encodeURIComponent(code.trim())}`)).data,
  prochaineReference: async (categorieId: number | null) =>
    (
      await api.get<{ reference: string; prefixe: string }>("/magasin/materiels/prochaine-reference", {
        params: nettoyer({ categorie_id: categorieId }),
      })
    ).data,
  genererCodeBarre: async (id: number) => (await api.post<Materiel>(`/magasin/materiels/${id}/code-barre`)).data,
  creer: async (data: MaterielPayload) => (await api.post<Materiel>("/magasin/materiels", data)).data,
  modifier: async (id: number, data: MaterielUpdate) =>
    (await api.put<Materiel>(`/magasin/materiels/${id}`, data)).data,
  supprimer: async (id: number) => {
    await api.delete(`/magasin/materiels/${id}`);
  },
  actionsMasse: async (ids: number[], action: "etat" | "emplacement" | "categorie", valeur: string | number | null) =>
    (await api.post<ActionMasseResultat>("/magasin/materiels/actions-masse", { ids, action, valeur })).data,
};

export interface FiltresMouvements {
  materiel_id?: number | null;
  emprunteur_id?: number | null;
  en_cours?: boolean;
  en_retard?: boolean;
  date_debut?: string;
  date_fin?: string;
  tri?: string;
  page?: number;
  page_size?: number;
}

export const mouvementsApi = {
  lister: async (f: FiltresMouvements) =>
    (await api.get<Page<Mouvement>>("/magasin/mouvements", { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Mouvement>(`/magasin/mouvements/${id}`)).data,
  enCours: async () => (await api.get<Mouvement[]>("/magasin/mouvements/en-cours")).data,
  retards: async () => (await api.get<Mouvement[]>("/magasin/mouvements/retards")).data,
  sortie: async (data: SortiePayload) => (await api.post<Mouvement>("/magasin/mouvements/sortie", data)).data,
  retour: async (id: number, data: RetourPayload) =>
    (await api.post<Mouvement>(`/magasin/mouvements/${id}/retour`, data)).data,
};

export interface FiltresEmprunteurs {
  actif?: boolean;
  q?: string;
  service?: string;
  tri?: string;
  page?: number;
  page_size?: number;
}

export const emprunteursApi = {
  lister: async (f: FiltresEmprunteurs) =>
    (await api.get<Page<Emprunteur>>("/magasin/emprunteurs", { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Emprunteur>(`/magasin/emprunteurs/${id}`)).data,
  creer: async (data: EmprunteurPayload) => (await api.post<Emprunteur>("/magasin/emprunteurs", data)).data,
  modifier: async (id: number, data: EmprunteurUpdate) =>
    (await api.put<Emprunteur>(`/magasin/emprunteurs/${id}`, data)).data,
};

export const statsApi = {
  dashboard: async () => (await api.get<Dashboard>("/magasin/stats/dashboard")).data,
  rapports: async (date_debut: string, date_fin: string) =>
    (await api.get<Rapport>("/magasin/stats/rapports", { params: nettoyer({ date_debut, date_fin }) })).data,
};

export const imagesApi = {
  lister: async (materielId: number) =>
    (await api.get<ImageMateriel[]>(`/magasin/materiels/${materielId}/images`)).data,
  envoyer: async (materielId: number, fichier: File) =>
    (
      await api.post<ImageMateriel>(`/magasin/materiels/${materielId}/images`, fichier, {
        headers: { "Content-Type": fichier.type || "application/octet-stream" },
        timeout: 60000,
      })
    ).data,
  contenu: async (materielId: number, nom: string) =>
    (await api.get<Blob>(`/magasin/materiels/${materielId}/images/${nom}`, { responseType: "blob" })).data,
  supprimer: async (materielId: number, nom: string) => {
    await api.delete(`/magasin/materiels/${materielId}/images/${nom}`);
  },
};

export interface FiltresJournal {
  date_debut?: string;
  date_fin?: string;
  utilisateur_id?: number | null;
  action?: string;
  entite?: string;
  q?: string;
  page?: number;
  page_size?: number;
}

export const journalApi = {
  lister: async (f: FiltresJournal) =>
    (await api.get<Page<EntreeJournal>>("/magasin/journal", { params: nettoyer({ ...f }) })).data,
  actions: async () => (await api.get<ActionJournal[]>("/magasin/journal/actions")).data,
};

export const inventairesApi = {
  lister: async () => (await api.get<InventaireResume[]>("/magasin/inventaires")).data,
  demarrer: async (remarque: string | null) =>
    (await api.post<InventaireResume>("/magasin/inventaires", { remarque })).data,
  detail: async (ref: string) =>
    (await api.get<InventaireDetail>(`/magasin/inventaires/${encodeURIComponent(ref)}`)).data,
  scanner: async (ref: string, code_barre: string, etat_constate: EtatConstate, remarque: string | null) =>
    (
      await api.post<ScanInventaire>(`/magasin/inventaires/${encodeURIComponent(ref)}/scan`, {
        code_barre,
        etat_constate,
        remarque,
      })
    ).data,
  annulerPointage: async (ref: string, materielId: number) =>
    (
      await api.delete<InventaireResume>(
        `/magasin/inventaires/${encodeURIComponent(ref)}/pointages/${materielId}`,
      )
    ).data,
  cloturer: async (ref: string) =>
    (await api.post<InventaireDetail>(`/magasin/inventaires/${encodeURIComponent(ref)}/cloturer`)).data,
};

// ======================================================================= Administration
export const comptesApi = {
  lister: async (f: { q?: string; actif?: boolean; tri?: string; page?: number; page_size?: number }) =>
    (await api.get<Page<Compte>>("/admin/comptes", { params: nettoyer({ ...f }) })).data,
  creer: async (data: CompteCreate) => (await api.post<Compte>("/admin/comptes", data)).data,
  modifier: async (id: number, data: CompteUpdate) => (await api.put<Compte>(`/admin/comptes/${id}`, data)).data,
  motDePasseProvisoire: async (id: number, nouveau: string) => {
    await api.put(`/admin/comptes/${id}/mot-de-passe`, { nouveau_mot_de_passe: nouveau });
  },
  matrice: async () => (await api.get<MatriceOut>("/admin/roles")).data,
};

export interface FiltresJournauxConsolides extends FiltresJournal {
  secteur?: "securite" | "magasin" | "informatique" | "rh" | "";
}

export const supervisionApi = {
  tableauBord: async () => (await api.get<TableauBordGeneral>("/admin/tableau-bord")).data,
  journaux: async (f: FiltresJournauxConsolides) =>
    (await api.get<Page<EntreeJournalConsolide>>("/admin/journaux", { params: nettoyer({ ...f }) })).data,
  actions: async () => (await api.get<AuthActionJournal[]>("/admin/journaux/actions")).data,
  acquitterHorloge: async () => {
    await api.post("/admin/horloge/acquitter");
  },
  parametres: async () => (await api.get<ParametresOut>("/admin/parametres")).data,
  modifierParametres: async (data: ParametresIn) => (await api.put<ParametresOut>("/admin/parametres", data)).data,
};

export const sauvegardesApi = {
  etat: async () => (await api.get<EtatSauvegardesOut>("/admin/sauvegardes")).data,
  creer: async () => (await api.post<Sauvegarde>("/admin/sauvegardes", null, { timeout: LONG })).data,
  supprimer: async (nom: string) => {
    await api.delete(`/admin/sauvegardes/${encodeURIComponent(nom)}`);
  },
  copierExterne: async (nom: string) =>
    (await api.post<Sauvegarde>(`/admin/sauvegardes/${encodeURIComponent(nom)}/copier-externe`, null, { timeout: LONG }))
      .data,
  testerDestination: async (destination: string) =>
    (await api.post<{ detail: string }>("/admin/sauvegardes/tester-destination", { destination })).data,
  restaurer: async (nom: string) =>
    (
      await api.post<ResultatRestauration>(
        `/admin/sauvegardes/${encodeURIComponent(nom)}/restaurer`,
        { confirmation: "RESTAURER" },
        { timeout: LONG },
      )
    ).data,
  restaurerFichier: async (fichier: File) =>
    (
      await api.post<ResultatRestauration>("/admin/sauvegardes/restaurer-fichier", fichier, {
        params: { confirmation: "RESTAURER" },
        headers: { "Content-Type": "application/zip" },
        timeout: LONG,
      })
    ).data,
  importerGtvStock: async () =>
    (await api.post<RapportImport>("/admin/import-gtvstock", { confirmation: true }, { timeout: LONG })).data,
  importerGtvStockFichier: async (fichier: File) =>
    (
      await api.post<RapportImport>("/admin/import-gtvstock/fichier", fichier, {
        headers: { "Content-Type": "application/zip" },
        timeout: LONG,
      })
    ).data,
};

export const aProposApi = {
  lire: async () => (await api.get<APropos>("/a-propos")).data,
};

export const devApi = {
  seedDemo: async () => (await api.post<{ detail: string }>("/dev/seed-demo")).data,
};

// ======================================================================= Réservations (v2)
export interface FiltresReservations {
  statut?: string;
  emprunteur_id?: number | null;
  materiel_id?: number | null;
  du?: string;
  au?: string;
  q?: string;
  a_venir?: boolean;
  tri?: string;
  page?: number;
  page_size?: number;
}

export const reservationsApi = {
  lister: async (f: FiltresReservations) =>
    (await api.get<Page<Reservation>>("/magasin/reservations", { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Reservation>(`/magasin/reservations/${id}`)).data,
  aPreparer: async () => (await api.get<Reservation[]>("/magasin/reservations/a-preparer")).data,
  compteurs: async () =>
    (await api.get<{ a_preparer: number; non_honorees: number; a_venir: number }>("/magasin/reservations/compteurs")).data,
  planning: async (f: { du: string; au: string; categorie_id?: number | null; q?: string; occupes_seulement?: boolean }) =>
    (await api.get<Planning>("/magasin/reservations/planning", { params: nettoyer({ ...f }) })).data,
  disponibilite: async (materiel_ids: number[], date_debut: string, date_fin: string, exclure_reservation_id?: number | null) =>
    (
      await api.post<Disponibilite[]>("/magasin/reservations/disponibilite", {
        materiel_ids,
        date_debut,
        date_fin,
        exclure_reservation_id: exclure_reservation_id ?? null,
      })
    ).data,
  creer: async (data: ReservationPayload) => (await api.post<Reservation>("/magasin/reservations", data)).data,
  modifier: async (id: number, data: ReservationPayload) =>
    (await api.put<Reservation>(`/magasin/reservations/${id}`, data)).data,
  annuler: async (id: number, motif?: string) =>
    (await api.post<Reservation>(`/magasin/reservations/${id}/annuler`, { motif: motif || null })).data,
  honorer: async (id: number) => (await api.post<ResultatHonorer>(`/magasin/reservations/${id}/honorer`, {})).data,
};

// ======================================================================= Recherche globale (Ctrl+K)
export const rechercheApi = {
  chercher: async (q: string, signal?: AbortSignal) =>
    (await api.get<ResultatRecherche>("/recherche", { params: { q }, signal })).data,
};
