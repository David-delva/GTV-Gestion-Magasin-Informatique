import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { categoriesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Champ } from "@/components/Champ";
import { Chargement } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import type { Categorie } from "@/types";

const schema = z.object({
  nom: z.string().trim().min(1, "Le nom est obligatoire.").max(100),
  prefixe: z
    .string()
    .trim()
    .refine((v) => v === "" || /^[A-Za-z0-9]{2,6}$/.test(v), "2 à 6 lettres ou chiffres (ex. CAM)."),
  description: z.string(),
});
type Valeurs = z.infer<typeof schema>;

function FormulaireCategorie({
  initial,
  onValider,
  onAnnuler,
}: {
  initial?: Categorie;
  onValider: (v: Valeurs) => Promise<void>;
  onAnnuler: () => void;
}) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: { nom: initial?.nom ?? "", prefixe: initial?.prefixe ?? "", description: initial?.description ?? "" },
  });
  return (
    <form onSubmit={handleSubmit(onValider)} className="space-y-4" noValidate>
      <Champ label="Nom" requis erreur={errors.nom?.message}>
        <input autoFocus className={`input ${errors.nom ? "input-error" : ""}`} {...register("nom")} />
      </Champ>
      <Champ
        label="Préfixe des références"
        erreur={errors.prefixe?.message}
        aide={
          initial
            ? "Modifier le préfixe ne renomme pas les références existantes : seule la suite de la série change."
            : "Vide : proposé automatiquement à partir du nom. Références : GTV-<PRÉFIXE>-001, 002…"
        }
      >
        <input className={`input font-mono uppercase ${errors.prefixe ? "input-error" : ""}`} maxLength={6} placeholder="CAM" {...register("prefixe")} />
      </Champ>
      <Champ label="Description">
        <textarea rows={2} className="input" {...register("description")} />
      </Champ>
      <div className="flex justify-end gap-2">
        <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
          Annuler
        </button>
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Enregistrement…" : initial ? "Enregistrer" : "Créer"}
        </button>
      </div>
    </form>
  );
}

/** Fenêtre de gestion des catégories et de leurs préfixes de références. */
export function GestionCategories({ ouvert, onFermer }: { ouvert: boolean; onFermer: () => void }) {
  const { peut } = useAuth();
  const estAdmin = peut("magasin.administration");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [edition, setEdition] = useState<{ ouvert: boolean; cible?: Categorie }>({ ouvert: false });
  const [aSupprimer, setASupprimer] = useState<Categorie | null>(null);
  const { data: categories = [], isLoading } = useQuery({ queryKey: ["categories"], queryFn: categoriesApi.lister });

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["categories"] });

  const suppression = useMutation({
    mutationFn: (c: Categorie) => categoriesApi.supprimer(c.id),
    onSuccess: async () => {
      toast.succes("Catégorie supprimée.");
      setASupprimer(null);
      await invalider();
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setASupprimer(null);
    },
  });

  const enregistrer = async (v: Valeurs) => {
    const payload = { nom: v.nom.trim(), prefixe: v.prefixe.trim().toUpperCase() || null, description: v.description.trim() || null };
    try {
      if (edition.cible) {
        await categoriesApi.modifier(edition.cible.id, payload);
        toast.succes("Catégorie modifiée.");
      } else {
        const c = await categoriesApi.creer(payload);
        toast.succes(`Catégorie créée (préfixe ${c.prefixe ?? "—"}).`);
      }
      await invalider();
      setEdition({ ouvert: false });
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  return (
    <>
      <Modal ouvert={ouvert && !edition.ouvert} titre="Catégories et séries de références" onFermer={onFermer} largeur="lg">
        <div className="mb-3 flex items-center justify-between gap-4">
          <p className="text-sm text-slate-500">
            Chaque catégorie a un préfixe : les nouveaux matériels reçoivent automatiquement la référence suivante de
            sa série (ex. GTV-CAM-016).
          </p>
          <button type="button" className="btn-primary btn-sm shrink-0" onClick={() => setEdition({ ouvert: true })}>
            <Plus className="h-4 w-4" /> Nouvelle catégorie
          </button>
        </div>
        {isLoading ? (
          <Chargement />
        ) : (
          <div className="overflow-hidden rounded-lg border border-slate-200">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Préfixe</th>
                  <th>Catégorie</th>
                  <th>Série</th>
                  <th className="!text-right">Matériels</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {categories.map((c) => (
                  <tr key={c.id}>
                    <td className="font-mono font-semibold text-brand-800">{c.prefixe ?? "—"}</td>
                    <td>
                      {c.nom}
                      {c.description && <div className="max-w-xs truncate text-xs text-slate-400">{c.description}</div>}
                    </td>
                    <td className="font-mono text-xs text-slate-500">GTV-{c.prefixe ?? "?"}-001…</td>
                    <td className="text-right">{c.nb_materiels}</td>
                    <td className="text-right">
                      <div className="inline-flex gap-1">
                        <button type="button" className="btn-ghost btn-sm" title="Modifier" onClick={() => setEdition({ ouvert: true, cible: c })}>
                          <Pencil className="h-4 w-4" />
                        </button>
                        {estAdmin && (
                          <button type="button" className="btn-ghost btn-sm text-red-600" title="Supprimer" onClick={() => setASupprimer(c)}>
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>

      <Modal
        ouvert={ouvert && edition.ouvert}
        titre={edition.cible ? `Modifier « ${edition.cible.nom} »` : "Nouvelle catégorie"}
        onFermer={() => setEdition({ ouvert: false })}
        largeur="sm"
      >
        {edition.ouvert && (
          <FormulaireCategorie
            key={edition.cible?.id ?? "nouvelle"}
            initial={edition.cible}
            onValider={enregistrer}
            onAnnuler={() => setEdition({ ouvert: false })}
          />
        )}
      </Modal>

      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Supprimer cette catégorie ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={suppression.isPending}
        message={`La catégorie « ${aSupprimer?.nom ?? ""} » sera supprimée. C'est impossible si du matériel y est rattaché.`}
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && suppression.mutate(aSupprimer)}
      />
    </>
  );
}
