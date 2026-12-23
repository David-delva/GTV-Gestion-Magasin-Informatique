import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { agentsApi, equipementsApi, typesApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import type { OptionRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { telecharger } from "@/lib/telecharger";
import type { Params } from "@/api/endpoints";
import type { EtatEquipement } from "@/types";

export const ETATS_EQUIPEMENT: EtatEquipement[] = ["en_service", "en_stock", "en_pret", "en_maintenance", "reforme"];

export const SERVICES_GTV = ["Rédaction", "Production", "Technique", "Informatique", "Administration", "Direction"];

/** Types d'équipement (référentiel), partagés par toutes les pages. */
export function useTypesEquipement() {
  return useQuery({ queryKey: ["info-types"], queryFn: typesApi.lister, staleTime: 60_000 });
}

/** Agents actifs sous forme d'options pour <SelectRecherche>. */
export function useOptionsAgents(actif = true): OptionRecherche[] {
  const { data } = useQuery({
    queryKey: ["info-agents", "options", actif],
    queryFn: () => agentsApi.lister({ actif, page_size: 500 }),
    staleTime: 30_000,
  });
  return (data?.items ?? []).map((a) => ({
    valeur: a.id,
    libelle: a.nom_complet,
    detail: [a.service, a.fonction, a.matricule].filter(Boolean).join(" · "),
  }));
}

/** Équipements sous forme d'options (hors réformés), pour choisir l'objet d'une intervention ou d'une installation. */
export function useOptionsEquipements(): OptionRecherche[] {
  const { data } = useQuery({
    queryKey: ["info-equipements", "options"],
    queryFn: () => equipementsApi.lister({ page_size: 500 }),
    staleTime: 30_000,
  });
  return (data?.items ?? []).map((e) => ({
    valeur: e.id,
    libelle: `${e.identifiant} · ${e.designation}`,
    detail: [e.agent_nom, e.service, e.numero_serie].filter(Boolean).join(" · "),
  }));
}

/** Téléchargement d'un export (Excel ou PDF) avec message de réussite ou d'erreur. */
export function useTelechargement() {
  const toast = useToast();
  const [enCours, setEnCours] = useState<string | null>(null);
  const lancer = async (url: string, params: Params, defaut: string) => {
    setEnCours(url);
    try {
      const nom = await telecharger(url, params, defaut);
      toast.succes("Téléchargement terminé.", { detail: nom });
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setEnCours(null);
    }
  };
  return { enCours, lancer };
}

/** Texte saisi → valeur envoyée à l'API (chaîne vide = null). */
export function texteOuNull(v: string | null | undefined): string | null {
  const t = (v ?? "").trim();
  return t === "" ? null : t;
}
