import { journalApi } from "@/api/endpoints";
import { VueJournal } from "@/components/VueJournal";

export function JournalPage() {
  return (
    <VueJournal
      titre="Journal du Magasin"
      sousTitre="Opérations du Magasin : matériel, sorties, retours, inventaires. Qui a fait quoi, et quand."
      cle="journal-magasin"
      lister={journalApi.lister}
      actions={journalApi.actions}
    />
  );
}
