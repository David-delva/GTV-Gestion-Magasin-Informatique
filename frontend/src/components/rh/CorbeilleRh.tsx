import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Trash2, Undo2 } from "lucide-react";
import { corbeilleRhApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { Chargement, EtatVide, MessageErreur } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";
import type { ElementCorbeille } from "@/types";
import { useActualiserRh } from "./communs";

const MOT = "SUPPRIMER";
const LIBELLES_TYPE = {
  agent: "Dossier agent",
  contrat: "Contrat",
  document: "Document",
  dirigeant: "Historique de la direction",
} as const;

function SuppressionForm({ element, onFermer }: { element: ElementCorbeille; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [saisie, setSaisie] = useState("");
  const supprimer = useMutation({
    mutationFn: () => corbeilleRhApi.supprimer(element, saisie.trim()),
    onSuccess: async () => {
      toast.succes("Supprimé définitivement.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  return (
    <Modal
      ouvert
      titre="Supprimer définitivement ?"
      onFermer={onFermer}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={supprimer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-danger" disabled={saisie.trim() !== MOT || supprimer.isPending} onClick={() => supprimer.mutate()}>
            Supprimer définitivement
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          « {element.libelle} » sera effacé
          {element.type === "agent" ? " avec ses contrats, ses documents et leurs fichiers" : ""}
          {element.type === "dirigeant" ? " avec son portrait" : ""}. Cette action est
          irréversible : seule une sauvegarde permettrait de le retrouver.
        </p>
        <Champ label={`Saisissez ${MOT} pour confirmer`}>
          <input autoFocus className="input" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        </Champ>
      </div>
    </Modal>
  );
}

export function CorbeilleRh() {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const { data, isLoading, error } = useQuery({ queryKey: ["rh", "corbeille"], queryFn: corbeilleRhApi.lister });
  const [aSupprimer, setASupprimer] = useState<ElementCorbeille | null>(null);
  const restaurer = useMutation({
    mutationFn: corbeilleRhApi.restaurer,
    onSuccess: () => toast.succes("Élément restauré."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => actualiser(),
  });

  return (
    <>
      {error && <MessageErreur message={messageErreur(error)} />}
      <div className="card overflow-hidden">
        {isLoading || !data ? (
          <Chargement />
        ) : data.length === 0 ? (
          <EtatVide icone={<Trash2 className="h-10 w-10" />} titre="La corbeille est vide" />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Élément</th>
                  <th>Type</th>
                  <th>Supprimé le</th>
                  <th>Par</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.map((e) => (
                  <tr key={`${e.type}-${e.id}`}>
                    <td className="max-w-[20rem]">
                      <div className="truncate">{e.libelle}</div>
                      {e.detail && <div className="truncate text-xs text-slate-500">{e.detail}</div>}
                    </td>
                    <td>{LIBELLES_TYPE[e.type]}</td>
                    <td>{formatDateHeure(e.supprime_le)}</td>
                    <td>{e.supprime_par ?? "—"}</td>
                    <td className="text-right">
                      <div className="inline-flex gap-1">
                        <button type="button" className="btn-ghost btn-sm" disabled={restaurer.isPending} onClick={() => restaurer.mutate(e)}>
                          <Undo2 className="h-4 w-4" /> Restaurer
                        </button>
                        <button type="button" className="btn-ghost btn-sm text-red-600" title="Supprimer définitivement" aria-label={`Supprimer définitivement ${e.libelle}`} onClick={() => setASupprimer(e)}>
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {aSupprimer && <SuppressionForm element={aSupprimer} onFermer={() => setASupprimer(null)} />}
    </>
  );
}
