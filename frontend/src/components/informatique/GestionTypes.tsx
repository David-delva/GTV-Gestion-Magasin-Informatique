import { Fragment, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Pencil, Plus, X } from "lucide-react";
import { typesApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { BadgeActif } from "@/components/Badges";
import { Chargement } from "@/components/Feedback";
import { useTypesEquipement } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import type { TypeEquipement } from "@/types";

interface Edition {
  id: number | null;
  nom: string;
  prefixe: string;
  description: string;
}

const VIDE: Edition = { id: null, nom: "", prefixe: "", description: "" };

/** Types d'équipement : le préfixe forme l'identifiant (GTV-IT-<PRÉFIXE>-001). Un type utilisé se désactive. */
export function GestionTypes({ ouvert, onFermer }: { ouvert: boolean; onFermer: () => void }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { data: types = [], isLoading } = useTypesEquipement();
  const [edition, setEdition] = useState<Edition | null>(null);

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["info-types"] });

  const enregistrer = useMutation({
    mutationFn: async (e: Edition) => {
      const commun = { nom: e.nom.trim(), prefixe: e.prefixe.trim().toUpperCase() || null, description: e.description.trim() || null };
      return e.id === null ? typesApi.creer(commun) : typesApi.modifier(e.id, commun);
    },
    onSuccess: async () => {
      toast.succes("Type enregistré.");
      setEdition(null);
      await invalider();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const basculer = useMutation({
    mutationFn: (t: TypeEquipement) => typesApi.modifier(t.id, { actif: !t.actif }),
    onSuccess: invalider,
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const formulaire = edition && (
    <tr className="bg-brand-50/40">
      <td>
        <input autoFocus className="input" placeholder="Ordinateur portable" value={edition.nom} onChange={(e) => setEdition({ ...edition, nom: e.target.value })} />
      </td>
      <td>
        <input
          className="input w-24 font-mono uppercase"
          maxLength={6}
          placeholder="Auto"
          value={edition.prefixe}
          onChange={(e) => setEdition({ ...edition, prefixe: e.target.value })}
        />
      </td>
      <td>
        <input className="input" value={edition.description} onChange={(e) => setEdition({ ...edition, description: e.target.value })} />
      </td>
      <td colSpan={2} className="text-right">
        <div className="inline-flex gap-1">
          <button type="button" className="btn-primary btn-sm" disabled={!edition.nom.trim() || enregistrer.isPending} onClick={() => enregistrer.mutate(edition)} title="Enregistrer">
            <Check className="h-4 w-4" />
          </button>
          <button type="button" className="btn-ghost btn-sm" onClick={() => setEdition(null)} title="Annuler">
            <X className="h-4 w-4" />
          </button>
        </div>
      </td>
    </tr>
  );

  return (
    <Modal ouvert={ouvert} titre="Types d'équipement" onFermer={onFermer} largeur="lg">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-xs text-slate-500">
          Changer un préfixe ne renomme pas les équipements déjà enregistrés.
        </p>
        <button type="button" className="btn-secondary btn-sm" onClick={() => setEdition(VIDE)} disabled={edition !== null}>
          <Plus className="h-3.5 w-3.5" /> Nouveau type
        </button>
      </div>
      {isLoading ? (
        <Chargement />
      ) : (
        <table className="table-base">
          <thead>
            <tr>
              <th>Nom</th>
              <th>Préfixe</th>
              <th>Description</th>
              <th>Équipements</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {edition?.id === null && formulaire}
            {types.map((t) =>
              edition?.id === t.id ? (
                <Fragment key={t.id}>{formulaire}</Fragment>
              ) : (
                <tr key={t.id} className={!t.actif ? "opacity-60" : undefined}>
                  <td className="font-medium">{t.nom}</td>
                  <td className="font-mono">{t.prefixe}</td>
                  <td className="text-sm text-slate-600">{t.description ?? "—"}</td>
                  <td>{t.nb_equipements}</td>
                  <td className="text-right">
                    <div className="inline-flex items-center gap-1">
                      <button type="button" className="btn-ghost btn-sm" title="Modifier" disabled={edition !== null} onClick={() => setEdition({ id: t.id, nom: t.nom, prefixe: t.prefixe, description: t.description ?? "" })}>
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button type="button" className="btn-ghost btn-sm" title={t.actif ? "Désactiver" : "Réactiver"} onClick={() => basculer.mutate(t)}>
                        <BadgeActif actif={t.actif} />
                      </button>
                    </div>
                  </td>
                </tr>
              ),
            )}
          </tbody>
        </table>
      )}
    </Modal>
  );
}
