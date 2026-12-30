import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileUp, Paperclip, Trash2 } from "lucide-react";
import { piecesJointesApi, type EntitePieceJointe } from "@/api/informatique";
import { ErreurMessage, messageErreur } from "@/api/client";
import { Chargement } from "@/components/Feedback";
import { ConfirmDialog } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure, formatTaille } from "@/lib/format";
import type { PieceJointe } from "@/types";

const ACCEPTE = ".pdf,.jpg,.jpeg,.png,.webp,.txt,.doc,.docx,.xlsx";
const TAILLE_MAX = 10 * 1024 * 1024;

interface Props {
  entite: EntitePieceJointe;
  id: number;
  /** Ajout et suppression permis (permission vérifiée aussi par le serveur). */
  modifiable: boolean;
}

/** Factures, bons de livraison, rapports d'intervention, photos… joints à un équipement ou une intervention. */
export function PiecesJointes({ entite, id, modifiable }: Props) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const champ = useRef<HTMLInputElement>(null);
  const [aSupprimer, setASupprimer] = useState<PieceJointe | null>(null);
  const cle = ["info-pieces", entite, id];

  const { data = [], isLoading } = useQuery({ queryKey: cle, queryFn: () => piecesJointesApi.lister(entite, id) });

  const envoyer = useMutation({
    mutationFn: async (fichiers: File[]) => {
      for (const f of fichiers) {
        if (f.size > TAILLE_MAX) throw new ErreurMessage(`« ${f.name} » dépasse 10 Mo.`);
        await piecesJointesApi.envoyer(entite, id, f);
      }
      return fichiers.length;
    },
    onSuccess: (n) => toast.succes(n > 1 ? `${n} pièces jointes ajoutées.` : "Pièce jointe ajoutée."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: cle }),
  });

  const supprimer = useMutation({
    mutationFn: (p: PieceJointe) => piecesJointesApi.supprimer(p.id),
    onSuccess: () => toast.succes("Pièce jointe supprimée."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setASupprimer(null);
      await queryClient.invalidateQueries({ queryKey: cle });
    },
  });

  const ouvrir = async (p: PieceJointe) => {
    try {
      const blob = await piecesJointesApi.contenu(p.id);
      const url = URL.createObjectURL(blob);
      const lien = document.createElement("a");
      lien.href = url;
      lien.download = p.nom_original;
      document.body.appendChild(lien);
      lien.click();
      lien.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 120000);
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  return (
    <div>
      {modifiable && (
        <div className="mb-3 flex items-center justify-between gap-2">
          <p className="text-xs text-slate-500">PDF, images, Word, Excel ou texte. 10 Mo au plus par fichier.</p>
          <input
            ref={champ}
            type="file"
            multiple
            accept={ACCEPTE}
            className="hidden"
            onChange={(e) => {
              const fichiers = Array.from(e.target.files ?? []);
              if (fichiers.length) envoyer.mutate(fichiers);
              e.target.value = "";
            }}
          />
          <button type="button" className="btn-secondary btn-sm" onClick={() => champ.current?.click()} disabled={envoyer.isPending}>
            <FileUp className="h-3.5 w-3.5" /> {envoyer.isPending ? "Envoi…" : "Ajouter"}
          </button>
        </div>
      )}
      {isLoading ? (
        <Chargement />
      ) : data.length === 0 ? (
        <p className="flex items-center gap-2 py-3 text-sm text-slate-400">
          <Paperclip className="h-4 w-4" /> Aucune pièce jointe.
        </p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {data.map((p) => (
            <li key={p.id} className="flex items-center gap-3 py-2 text-sm">
              <Paperclip className="h-4 w-4 shrink-0 text-slate-400" />
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium text-slate-800">{p.nom_original}</div>
                <div className="text-xs text-slate-500">
                  {formatTaille(p.taille)} · {formatDateHeure(p.ajoute_le)}
                  {p.ajoute_par ? ` · ${p.ajoute_par}` : ""}
                </div>
              </div>
              <button type="button" className="btn-ghost btn-sm" title="Télécharger" onClick={() => ouvrir(p)}>
                <Download className="h-4 w-4" />
              </button>
              {modifiable && (
                <button type="button" className="btn-ghost btn-sm text-red-600" title="Supprimer" onClick={() => setASupprimer(p)}>
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Supprimer cette pièce jointe ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={supprimer.isPending}
        message={aSupprimer ? `« ${aSupprimer.nom_original} » sera supprimé.` : ""}
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer)}
      />
    </div>
  );
}
