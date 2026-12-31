import { directionApi, personnelApi } from "@/api/rh";
import { Portrait } from "@/components/personne/Portrait";
import type { DirigeantOut } from "@/types";

interface Props {
  agentId: number;
  /** Nom du fichier : il change à chaque remplacement, ce qui recharge l'image */
  photo: string | null;
  nom: string;
  className?: string;
}

export function PhotoAgent({ agentId, photo, nom, className = "" }: Props) {
  return (
    <Portrait
      cle={["photo-agent", agentId, photo]}
      charger={() => personnelApi.photo(agentId)}
      presente={photo !== null}
      nom={nom}
      className={className}
    />
  );
}

/** Portrait d'une personne de l'historique : le sien, sinon la photo de sa fiche du personnel. */
export function PortraitDirigeant({ d, className = "" }: { d: DirigeantOut; className?: string }) {
  if (d.photo === null && d.agent_id !== null && d.agent_photo !== null)
    return <PhotoAgent agentId={d.agent_id} photo={d.agent_photo} nom={d.nom} className={className} />;
  return (
    <Portrait
      cle={["portrait-dirigeant", d.id, d.photo]}
      charger={() => directionApi.portrait(d.id)}
      presente={d.photo !== null}
      nom={d.nom}
      className={className}
    />
  );
}
