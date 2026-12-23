import { api } from "./client";
import { nettoyer, type FiltresJournal } from "./endpoints";
import type {
  Affectation,
  AffectationIn,
  Agent,
  AgentIn,
  AgentUpdate,
  ClotureInterventionIn,
  Equipement,
  EquipementCreate,
  EquipementUpdate,
  EtatEquipement,
  InformatiqueActionJournal,
  InformatiqueJournalOut,
  InformatiqueRetourIn,
  Installation,
  InterventionCreate,
  Intervention,
  InterventionUpdate,
  InventaireInfo,
  InventaireInfoDetail,
  Logiciel,
  LogicielIn,
  LogicielUpdate,
  MouvementInfo,
  Page,
  PieceJointe,
  PretIn,
  RapportInfo,
  ScanOut,
  StatutIntervention,
  TableauBordInfo,
  TypeEquipement,
  TypeEquipementIn,
  TypeEquipementUpdate,
} from "@/types";

const BASE = "/informatique";

export const typesApi = {
  lister: async () => (await api.get<TypeEquipement[]>(`${BASE}/types`)).data,
  creer: async (data: TypeEquipementIn) => (await api.post<TypeEquipement>(`${BASE}/types`, data)).data,
  modifier: async (id: number, data: TypeEquipementUpdate) =>
    (await api.put<TypeEquipement>(`${BASE}/types/${id}`, data)).data,
};

export interface FiltresAgents {
  q?: string;
  tri?: string;
  service?: string;
  actif?: boolean;
  page?: number;
  page_size?: number;
}

export const agentsApi = {
  lister: async (f: FiltresAgents) =>
    (await api.get<Page<Agent>>(`${BASE}/agents`, { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Agent>(`${BASE}/agents/${id}`)).data,
  creer: async (data: AgentIn) => (await api.post<Agent>(`${BASE}/agents`, data)).data,
  modifier: async (id: number, data: AgentUpdate) => (await api.put<Agent>(`${BASE}/agents/${id}`, data)).data,
};

export interface FiltresEquipements {
  q?: string;
  tri?: string;
  etat?: EtatEquipement | "";
  type_id?: number | null;
  service?: string;
  agent_id?: number | null;
  inclure_reformes?: boolean;
  page?: number;
  page_size?: number;
}

export const equipementsApi = {
  lister: async (f: FiltresEquipements) =>
    (await api.get<Page<Equipement>>(`${BASE}/equipements`, { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Equipement>(`${BASE}/equipements/${id}`)).data,
  parCode: async (code: string) =>
    (await api.get<Equipement>(`${BASE}/equipements/par-code/${encodeURIComponent(code.trim())}`)).data,
  creer: async (data: EquipementCreate) => (await api.post<Equipement>(`${BASE}/equipements`, data)).data,
  actionsMasse: async (ids: number[], action: "emplacement" | "service" | "type", valeur: string | number | null) =>
    (await api.post<{ modifies: number; inchanges: number }>(`${BASE}/equipements/actions-masse`, { ids, action, valeur }))
      .data,
  modifier: async (id: number, data: EquipementUpdate) =>
    (await api.put<Equipement>(`${BASE}/equipements/${id}`, data)).data,
  supprimer: async (id: number) => {
    await api.delete(`${BASE}/equipements/${id}`);
  },
  affectations: async (id: number) =>
    (await api.get<Affectation[]>(`${BASE}/equipements/${id}/affectations`)).data,
  mouvements: async (id: number) => (await api.get<MouvementInfo[]>(`${BASE}/equipements/${id}/mouvements`)).data,
  interventions: async (id: number) =>
    (await api.get<Intervention[]>(`${BASE}/equipements/${id}/interventions`)).data,
  logiciels: async (id: number) => (await api.get<Installation[]>(`${BASE}/equipements/${id}/logiciels`)).data,
  affecter: async (id: number, data: AffectationIn) =>
    (await api.post<Affectation>(`${BASE}/equipements/${id}/affecter`, data)).data,
  transferer: async (id: number, data: AffectationIn) =>
    (await api.post<Affectation>(`${BASE}/equipements/${id}/transferer`, data)).data,
  preter: async (id: number, data: PretIn) => (await api.post<Affectation>(`${BASE}/equipements/${id}/preter`, data)).data,
  retour: async (id: number, data: InformatiqueRetourIn) =>
    (await api.post<Equipement>(`${BASE}/equipements/${id}/retour`, data)).data,
  reformer: async (id: number, motif: string) =>
    (await api.post<Equipement>(`${BASE}/equipements/${id}/reformer`, { motif })).data,
};

export const affectationsApi = {
  lister: async (f: {
    tri?: string;
    agent_id?: number | null;
    service?: string;
    en_cours?: boolean;
    type?: "affectation" | "pret" | "";
    en_retard?: boolean;
    page?: number;
    page_size?: number;
  }) => (await api.get<Page<Affectation>>(`${BASE}/affectations`, { params: nettoyer({ ...f }) })).data,
};

export const mouvementsInfoApi = {
  lister: async (f: { type?: string; date_debut?: string; date_fin?: string; page?: number; page_size?: number }) =>
    (await api.get<Page<MouvementInfo>>(`${BASE}/mouvements`, { params: nettoyer({ ...f }) })).data,
};

export interface FiltresInterventions {
  tri?: string;
  statut?: StatutIntervention | "";
  ouvertes?: boolean;
  equipement_id?: number | null;
  type?: string;
  priorite?: string;
  q?: string;
  date_debut?: string;
  date_fin?: string;
  page?: number;
  page_size?: number;
}

export const interventionsApi = {
  lister: async (f: FiltresInterventions) =>
    (await api.get<Page<Intervention>>(`${BASE}/interventions`, { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<Intervention>(`${BASE}/interventions/${id}`)).data,
  creer: async (data: InterventionCreate) => (await api.post<Intervention>(`${BASE}/interventions`, data)).data,
  modifier: async (id: number, data: InterventionUpdate) =>
    (await api.put<Intervention>(`${BASE}/interventions/${id}`, data)).data,
  cloturer: async (id: number, data: ClotureInterventionIn) =>
    (await api.post<Intervention>(`${BASE}/interventions/${id}/cloturer`, data)).data,
  annuler: async (id: number, motif: string) =>
    (await api.post<Intervention>(`${BASE}/interventions/${id}/annuler`, { motif })).data,
};

export const logicielsApi = {
  lister: async (f: { q?: string; actif?: boolean; a_echeance?: boolean; tri?: string; page?: number; page_size?: number }) =>
    (await api.get<Page<Logiciel>>(`${BASE}/logiciels`, { params: nettoyer({ ...f }) })).data,
  creer: async (data: LogicielIn) => (await api.post<Logiciel>(`${BASE}/logiciels`, data)).data,
  modifier: async (id: number, data: LogicielUpdate) =>
    (await api.put<Logiciel>(`${BASE}/logiciels/${id}`, data)).data,
  installations: async (id: number) =>
    (await api.get<Installation[]>(`${BASE}/logiciels/${id}/installations`)).data,
  installer: async (id: number, equipement_id: number) =>
    (await api.post<Installation>(`${BASE}/logiciels/${id}/installations`, { equipement_id })).data,
  desinstaller: async (id: number, equipementId: number) => {
    await api.delete(`${BASE}/logiciels/${id}/installations/${equipementId}`);
  },
};

export type EntitePieceJointe = "equipement" | "intervention";

export const piecesJointesApi = {
  lister: async (entite: EntitePieceJointe, id: number) =>
    (await api.get<PieceJointe[]>(`${BASE}/${entite}/${id}/pieces-jointes`)).data,
  envoyer: async (entite: EntitePieceJointe, id: number, fichier: File) =>
    (
      await api.post<PieceJointe>(`${BASE}/${entite}/${id}/pieces-jointes`, fichier, {
        params: { nom: fichier.name },
        headers: { "Content-Type": fichier.type || "application/octet-stream" },
        timeout: 60000,
      })
    ).data,
  contenu: async (pieceId: number) =>
    (await api.get<Blob>(`${BASE}/pieces-jointes/${pieceId}`, { responseType: "blob" })).data,
  supprimer: async (pieceId: number) => {
    await api.delete(`${BASE}/pieces-jointes/${pieceId}`);
  },
};

export const inventairesInfoApi = {
  lister: async () => (await api.get<InventaireInfo[]>(`${BASE}/inventaires`)).data,
  demarrer: async (remarque: string | null) =>
    (await api.post<InventaireInfo>(`${BASE}/inventaires`, { remarque })).data,
  detail: async (ref: string) =>
    (await api.get<InventaireInfoDetail>(`${BASE}/inventaires/${encodeURIComponent(ref)}`)).data,
  scanner: async (ref: string, code: string, emplacement_constate: string | null) =>
    (
      await api.post<ScanOut>(`${BASE}/inventaires/${encodeURIComponent(ref)}/scan`, {
        code,
        emplacement_constate,
      })
    ).data,
  annulerPointage: async (ref: string, equipementId: number) => {
    await api.delete(`${BASE}/inventaires/${encodeURIComponent(ref)}/pointages/${equipementId}`);
  },
  cloturer: async (ref: string, mettre_a_jour_emplacements: boolean) =>
    (
      await api.post<InventaireInfoDetail>(`${BASE}/inventaires/${encodeURIComponent(ref)}/cloturer`, {
        mettre_a_jour_emplacements,
      })
    ).data,
};

export const statsInfoApi = {
  tableauBord: async () => (await api.get<TableauBordInfo>(`${BASE}/stats/tableau-bord`)).data,
  rapport: async (date_debut: string, date_fin: string) =>
    (await api.get<RapportInfo>(`${BASE}/stats/rapport`, { params: nettoyer({ date_debut, date_fin }) })).data,
};

export const journalInfoApi = {
  lister: async (f: FiltresJournal) =>
    (await api.get<Page<InformatiqueJournalOut>>(`${BASE}/journal`, { params: nettoyer({ ...f }) })).data,
  actions: async () => (await api.get<InformatiqueActionJournal[]>(`${BASE}/journal/actions`)).data,
};
