import { api } from "./client";
import { nettoyer, type FiltresJournal } from "./endpoints";
import type {
  AgentRhIn,
  AgentRhOut,
  AgentRhResume,
  AgentRhUpdate,
  CompteRhIn,
  CompteRhOut,
  CompteRhUpdate,
  ContratIn,
  ContratOut,
  DirigeantIn,
  DirigeantOut,
  DocumentOut,
  DocumentUpdate,
  ElementCorbeille,
  EvenementOut,
  Page,
  PosteIn,
  PosteOut,
  PosteUpdate,
  ReglagesRh,
  RhActionJournal,
  RhJournalOut,
  ServiceIn,
  ServiceOut,
  ServiceUpdate,
  SortieAgentIn,
  TableauBordRh,
} from "@/types";

const BASE = "/rh";

export const tableauBordRhApi = {
  lire: async () => (await api.get<TableauBordRh>(`${BASE}/tableau-bord`)).data,
};

export interface FiltresPersonnel {
  q?: string;
  tri?: string;
  service_id?: number | null;
  poste_id?: number | null;
  statut?: AgentRhOut["statut"] | "";
  actif?: boolean;
  page?: number;
  page_size?: number;
}

export const personnelApi = {
  lister: async (f: FiltresPersonnel) =>
    (await api.get<Page<AgentRhResume>>(`${BASE}/agents`, { params: nettoyer({ ...f }) })).data,
  detail: async (id: number) => (await api.get<AgentRhOut>(`${BASE}/agents/${id}`)).data,
  creer: async (data: AgentRhIn) => (await api.post<AgentRhOut>(`${BASE}/agents`, data)).data,
  modifier: async (id: number, data: AgentRhUpdate) => (await api.put<AgentRhOut>(`${BASE}/agents/${id}`, data)).data,
  corbeille: async (id: number) => {
    await api.delete(`${BASE}/agents/${id}`);
  },
  sortir: async (id: number, data: SortieAgentIn) =>
    (await api.post<AgentRhOut>(`${BASE}/agents/${id}/sortie`, data)).data,
  reintegrer: async (id: number) => (await api.post<AgentRhOut>(`${BASE}/agents/${id}/reintegration`)).data,
  historique: async (id: number) => (await api.get<EvenementOut[]>(`${BASE}/agents/${id}/historique`)).data,
  photo: async (id: number) => (await api.get<Blob>(`${BASE}/agents/${id}/photo`, { responseType: "blob" })).data,
  enregistrerPhoto: async (id: number, fichier: File) =>
    (
      await api.put<AgentRhOut>(`${BASE}/agents/${id}/photo`, fichier, {
        headers: { "Content-Type": fichier.type || "application/octet-stream" },
        timeout: 60000,
      })
    ).data,
  retirerPhoto: async (id: number) => {
    await api.delete(`${BASE}/agents/${id}/photo`);
  },
};

export type Echeance = "" | "expire" | "30" | "60" | "90";

export interface FiltresContrats {
  q?: string;
  tri?: string;
  echeance?: Echeance;
  type?: ContratOut["type"] | "";
  service_id?: number | null;
  agent_id?: number;
  page?: number;
  page_size?: number;
}

export const contratsApi = {
  lister: async (f: FiltresContrats) =>
    (await api.get<Page<ContratOut>>(`${BASE}/contrats`, { params: nettoyer({ ...f }) })).data,
  creer: async (agentId: number, data: ContratIn) =>
    (await api.post<ContratOut>(`${BASE}/agents/${agentId}/contrats`, data)).data,
  modifier: async (id: number, data: ContratIn) => (await api.put<ContratOut>(`${BASE}/contrats/${id}`, data)).data,
  renouveler: async (id: number, data: ContratIn) =>
    (await api.post<ContratOut>(`${BASE}/contrats/${id}/renouvellement`, data)).data,
  corbeille: async (id: number) => {
    await api.delete(`${BASE}/contrats/${id}`);
  },
};

export interface FiltresDocuments {
  q?: string;
  categorie?: DocumentOut["categorie"] | "";
  echeance?: Echeance;
  agent_id?: number;
  page?: number;
  page_size?: number;
}

export interface NouveauDocument {
  fichier: File;
  categorie: DocumentOut["categorie"];
  titre: string | null;
  date_expiration: string | null;
}

export const documentsApi = {
  lister: async (f: FiltresDocuments) =>
    (await api.get<Page<DocumentOut>>(`${BASE}/documents`, { params: nettoyer({ ...f }) })).data,
  ajouter: async (agentId: number, { fichier, ...champs }: NouveauDocument) =>
    (
      await api.post<DocumentOut>(`${BASE}/agents/${agentId}/documents`, fichier, {
        params: nettoyer({ ...champs, nom: fichier.name }),
        headers: { "Content-Type": fichier.type || "application/octet-stream" },
        timeout: 60000,
      })
    ).data,
  contenu: async (id: number) =>
    (await api.get<Blob>(`${BASE}/documents/${id}/fichier`, { responseType: "blob", timeout: 60000 })).data,
  modifier: async (id: number, data: DocumentUpdate) =>
    (await api.put<DocumentOut>(`${BASE}/documents/${id}`, data)).data,
  corbeille: async (id: number) => {
    await api.delete(`${BASE}/documents/${id}`);
  },
};

export const directionApi = {
  lister: async () => (await api.get<DirigeantOut[]>(`${BASE}/direction`)).data,
  creer: async (data: DirigeantIn) => (await api.post<DirigeantOut>(`${BASE}/direction`, data)).data,
  modifier: async (id: number, data: DirigeantIn) =>
    (await api.put<DirigeantOut>(`${BASE}/direction/${id}`, data)).data,
  corbeille: async (id: number) => {
    await api.delete(`${BASE}/direction/${id}`);
  },
  portrait: async (id: number) =>
    (await api.get<Blob>(`${BASE}/direction/${id}/portrait`, { responseType: "blob" })).data,
  enregistrerPortrait: async (id: number, fichier: File) => {
    await api.put(`${BASE}/direction/${id}/portrait`, fichier, {
      headers: { "Content-Type": fichier.type || "application/octet-stream" },
      timeout: 60000,
    });
  },
  retirerPortrait: async (id: number) => {
    await api.delete(`${BASE}/direction/${id}/portrait`);
  },
};

export const referentielsRhApi = {
  services: async () => (await api.get<ServiceOut[]>(`${BASE}/services`)).data,
  creerService: async (data: ServiceIn) => (await api.post<ServiceOut>(`${BASE}/services`, data)).data,
  modifierService: async (id: number, data: ServiceUpdate) =>
    (await api.put<ServiceOut>(`${BASE}/services/${id}`, data)).data,
  postes: async () => (await api.get<PosteOut[]>(`${BASE}/postes`)).data,
  creerPoste: async (data: PosteIn) => (await api.post<PosteOut>(`${BASE}/postes`, data)).data,
  modifierPoste: async (id: number, data: PosteUpdate) => (await api.put<PosteOut>(`${BASE}/postes/${id}`, data)).data,
  reglages: async () => (await api.get<ReglagesRh>(`${BASE}/reglages`)).data,
  modifierReglages: async (data: ReglagesRh) => (await api.put<ReglagesRh>(`${BASE}/reglages`, data)).data,
};

export const journalRhApi = {
  lister: async (f: FiltresJournal) =>
    (await api.get<Page<RhJournalOut>>(`${BASE}/journal`, { params: nettoyer({ ...f }) })).data,
  actions: async () => (await api.get<RhActionJournal[]>(`${BASE}/journal/actions`)).data,
};

export const corbeilleRhApi = {
  lister: async () => (await api.get<ElementCorbeille[]>(`${BASE}/corbeille`)).data,
  restaurer: async (e: ElementCorbeille) => {
    await api.post(`${BASE}/corbeille/${e.type}/${e.id}/restauration`);
  },
  supprimer: async (e: ElementCorbeille, confirmation: string) => {
    await api.post(`${BASE}/corbeille/${e.type}/${e.id}/suppression`, { confirmation });
  },
};

export const comptesRhApi = {
  lister: async () => (await api.get<CompteRhOut[]>(`${BASE}/comptes`)).data,
  creer: async (data: CompteRhIn) => (await api.post<CompteRhOut>(`${BASE}/comptes`, data)).data,
  modifier: async (id: number, data: CompteRhUpdate) =>
    (await api.put<CompteRhOut>(`${BASE}/comptes/${id}`, data)).data,
  motDePasse: async (id: number, nouveau_mot_de_passe: string) => {
    await api.put(`${BASE}/comptes/${id}/mot-de-passe`, { nouveau_mot_de_passe });
  },
  lier: async (id: number, agent_id: number | null) =>
    (await api.put<CompteRhOut>(`${BASE}/comptes/${id}/agent`, { agent_id })).data,
};
