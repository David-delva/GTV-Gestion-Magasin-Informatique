import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { equipementsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { EnTetePage } from "@/components/Feedback";
import { EquipementForm } from "@/components/informatique/EquipementForm";
import { useToast } from "@/components/Toast";
import type { EquipementCreate } from "@/types";

export function EquipementNouveauPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();

  const creer = async (payload: EquipementCreate) => {
    try {
      const e = await equipementsApi.creer(payload);
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      await queryClient.invalidateQueries({ queryKey: ["info-types"] });
      toast.succes(`Équipement ${e.identifiant} créé.`);
      navigate(`/informatique/equipements/${e.id}`, { replace: true });
    } catch (err) {
      toast.erreur(messageErreur(err));
    }
  };

  return (
    <div>
      <EnTetePage titre="Nouvel équipement" sousTitre="Il entre dans le parc en stock ; affectez-le ensuite depuis sa fiche." />
      <div className="card p-6">
        <EquipementForm onValider={creer} onAnnuler={() => navigate(-1)} />
      </div>
    </div>
  );
}
