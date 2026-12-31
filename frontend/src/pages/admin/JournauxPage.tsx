import { supervisionApi } from "@/api/endpoints";
import { VueJournal } from "@/components/VueJournal";

export function JournauxPage() {
  return (
    <VueJournal
      titre="Journaux consolidés"
      sousTitre="Sécurité (connexions, comptes, sauvegardes) et activité des trois secteurs, triées par date."
      cle="journaux-consolides"
      lister={supervisionApi.journaux}
      actions={supervisionApi.actions}
      consolide
    />
  );
}
