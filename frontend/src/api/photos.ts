import { api } from "./client";

/** Photo d'une personne : mêmes appels dans chaque secteur, sous l'adresse de sa fiche. */
function apiPhoto(fiche: (id: number) => string) {
  return {
    lire: async (id: number) => (await api.get<Blob>(`${fiche(id)}/photo`, { responseType: "blob" })).data,
    enregistrer: async (id: number, fichier: File) => {
      await api.put(`${fiche(id)}/photo`, fichier, {
        headers: { "Content-Type": fichier.type || "application/octet-stream" },
        timeout: 60000,
      });
    },
    retirer: async (id: number) => {
      await api.delete(`${fiche(id)}/photo`);
    },
  };
}

export const photosAgentsInfo = apiPhoto((id) => `/informatique/agents/${id}`);
export const photosEmprunteurs = apiPhoto((id) => `/magasin/emprunteurs/${id}`);
