import { journalInfoApi } from "@/api/informatique";
import { VueJournal } from "@/components/VueJournal";

export function JournalInfoPage() {
  return (
    <VueJournal
      titre="Journal Informatique"
      sousTitre="Opérations sur le parc : fiches, affectations, prêts, maintenance, logiciels, inventaires."
      cle="journal-informatique"
      lister={journalInfoApi.lister}
      actions={journalInfoApi.actions}
    />
  );
}
