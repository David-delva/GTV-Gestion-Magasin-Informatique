import { useQuery, useQueryClient } from "@tanstack/react-query";
import { referentielsRhApi } from "@/api/rh";
import { Statut } from "@/components/Badges";
import type { AgentRhOut, ContratOut, DocumentOut } from "@/types";

export type StatutAgent = AgentRhOut["statut"];
export type TypeContrat = ContratOut["type"];
export type CategorieDocument = DocumentOut["categorie"];

export const LIBELLES_STATUT_AGENT: Record<StatutAgent, string> = {
  fonctionnaire: "Fonctionnaire",
  contractuel: "Contractuel",
  pigiste: "Pigiste",
  stagiaire: "Stagiaire",
  a_preciser: "À préciser",
};

export const LIBELLES_TYPE_CONTRAT: Record<TypeContrat, string> = {
  cdi: "CDI",
  cdd: "CDD",
  stage: "Stage",
  pige: "Pige",
  detachement: "Détachement",
  autre: "Autre",
};

export const LIBELLES_CATEGORIE: Record<CategorieDocument, string> = {
  cv: "CV",
  identite: "Pièce d'identité",
  contrat: "Contrat",
  diplome: "Diplôme",
  arrete: "Arrêté",
  attestation: "Attestation",
  cnss: "CNSS",
  cnamgs: "CNAMGS",
  justificatif: "Justificatif",
  autre: "Autre",
};

/** Libellés d'un dictionnaire sous forme d'options de liste déroulante. */
export function options<K extends string>(libelles: Record<K, string>) {
  return (Object.entries(libelles) as [K, string][]).map(([valeur, libelle]) => (
    <option key={valeur} value={valeur}>
      {libelle}
    </option>
  ));
}

export function joursRestants(jours: number): string {
  if (jours === 0) return "aujourd'hui";
  if (jours > 0) return `dans ${jours} j`;
  return `depuis ${-jours} j`;
}

export function BadgeContrat({ etat, jours }: { etat: ContratOut["etat"]; jours: number | null }) {
  if (etat === "expire")
    return (
      <Statut ton="rouge" signale>
        Expiré {jours !== null && joursRestants(jours)}
      </Statut>
    );
  if (etat === "echeance")
    return (
      <Statut ton="ambre" signale>
        Expire {jours !== null && joursRestants(jours)}
      </Statut>
    );
  if (etat === "renouvele") return <Statut ton="gris">Renouvelé</Statut>;
  if (etat === "a_venir") return <Statut ton="bleu">À venir</Statut>;
  return <Statut ton="vert">En cours</Statut>;
}

export function BadgeDocument({ etat, jours }: { etat: DocumentOut["etat"]; jours: number | null }) {
  if (etat === "expire")
    return (
      <Statut ton="rouge" signale>
        Expiré {jours !== null && joursRestants(jours)}
      </Statut>
    );
  if (etat === "echeance")
    return (
      <Statut ton="ambre" signale>
        Expire {jours !== null && joursRestants(jours)}
      </Statut>
    );
  if (etat === "valide") return <Statut ton="vert">Valide</Statut>;
  return <span className="text-slate-400">—</span>;
}

export function useServicesRh(actif = true) {
  return useQuery({ queryKey: ["rh", "services"], queryFn: referentielsRhApi.services, enabled: actif });
}

export function usePostesRh(actif = true) {
  return useQuery({ queryKey: ["rh", "postes"], queryFn: referentielsRhApi.postes, enabled: actif });
}

/** Toute modification RH peut toucher les listes, la fiche et le tableau de bord. */
export function useActualiserRh() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: ["rh"] });
}
