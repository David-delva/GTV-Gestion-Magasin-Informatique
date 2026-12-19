import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { interventionsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { useOptionsEquipements } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { SelectRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { LIBELLES_PRIORITE, LIBELLES_TYPE_INTERVENTION } from "@/lib/format";
import type { PrioriteIntervention, TypeIntervention } from "@/types";

interface Props {
  ouvert: boolean;
  onFermer: () => void;
  /** Équipement imposé (depuis sa fiche) ; sinon l'utilisateur le choisit. */
  equipementId?: number;
}

/** Demande d'intervention : panne, maintenance préventive, installation… */
export function NouvelleIntervention({ ouvert, onFermer, equipementId }: Props) {
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const options = useOptionsEquipements();
  const [equipement, setEquipement] = useState<number | null>(equipementId ?? null);
  const [type, setType] = useState<TypeIntervention>("panne");
  const [priorite, setPriorite] = useState<PrioriteIntervention>("normale");
  const [description, setDescription] = useState("");
  const [demandeur, setDemandeur] = useState("");
  const [immobiliser, setImmobiliser] = useState(true);
  const [enCours, setEnCours] = useState(false);

  const cible = equipementId ?? equipement;
  const valide = cible !== null && description.trim().length >= 3;

  const fermer = () => {
    if (enCours) return;
    setDescription("");
    setDemandeur("");
    setType("panne");
    setPriorite("normale");
    setImmobiliser(true);
    if (!equipementId) setEquipement(null);
    onFermer();
  };

  const creer = async () => {
    if (cible === null) return;
    setEnCours(true);
    try {
      const i = await interventionsApi.creer({
        equipement_id: cible,
        type,
        priorite,
        description: description.trim(),
        demandeur: demandeur.trim() || null,
        immobiliser,
      });
      await queryClient.invalidateQueries({ queryKey: ["info-interventions"] });
      await queryClient.invalidateQueries({ queryKey: ["info-equipement"] });
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      toast.succes(`Intervention ${i.numero} enregistrée.`);
      setEnCours(false);
      fermer();
      navigate(`/informatique/interventions/${i.id}`);
    } catch (e) {
      toast.erreur(messageErreur(e));
      setEnCours(false);
    }
  };

  return (
    <Modal
      ouvert={ouvert}
      titre="Nouvelle intervention"
      onFermer={fermer}
      largeur="md"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={fermer} disabled={enCours}>
            Annuler
          </button>
          <button type="button" className="btn-primary" onClick={creer} disabled={!valide || enCours}>
            {enCours ? "Enregistrement…" : "Enregistrer"}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        {!equipementId && (
          <Champ label="Équipement" requis>
            <SelectRecherche options={options} valeur={equipement} onChange={setEquipement} placeholder="Identifiant, désignation, agent…" />
          </Champ>
        )}
        <div className="grid grid-cols-2 gap-4">
          <Champ label="Type">
            <select className="input" value={type} onChange={(e) => setType(e.target.value as TypeIntervention)}>
              {(Object.keys(LIBELLES_TYPE_INTERVENTION) as TypeIntervention[]).map((t) => (
                <option key={t} value={t}>
                  {LIBELLES_TYPE_INTERVENTION[t]}
                </option>
              ))}
            </select>
          </Champ>
          <Champ label="Priorité">
            <select className="input" value={priorite} onChange={(e) => setPriorite(e.target.value as PrioriteIntervention)}>
              {(Object.keys(LIBELLES_PRIORITE) as PrioriteIntervention[]).map((p) => (
                <option key={p} value={p}>
                  {LIBELLES_PRIORITE[p]}
                </option>
              ))}
            </select>
          </Champ>
        </div>
        <Champ label="Description du problème ou de la demande" requis>
          <textarea rows={4} className="input" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={4000} />
        </Champ>
        <Champ label="Demandeur" aide="Personne qui signale le problème.">
          <input className="input" value={demandeur} onChange={(e) => setDemandeur(e.target.value)} maxLength={150} />
        </Champ>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-0.5" checked={immobiliser} onChange={(e) => setImmobiliser(e.target.checked)} />
          <span>
            Immobiliser l'équipement (état « En maintenance » jusqu'à la clôture). Son état d'avant sera rétabli ensuite.
          </span>
        </label>
      </div>
    </Modal>
  );
}
