import type { ReactNode } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { useDebounce } from "@/lib/useDebounce";
import { categoriesApi, materielsApi } from "@/api/endpoints";
import { Champ } from "@/components/Champ";
import { LIBELLES_ETAT } from "@/lib/format";
import type { EtatMaterielManuel, Materiel, MaterielPayload } from "@/types";

const ETATS_MANUELS: EtatMaterielManuel[] = ["disponible", "en_reparation", "hors_service"];

const champReference = (creation: boolean) =>
  creation
    ? z.string().trim().max(100, "100 caractères maximum.")
    : z.string().trim().min(1, "La référence est obligatoire.").max(100, "100 caractères maximum.");

const construireSchema = (creation: boolean) =>
  z.object({
    reference: champReference(creation),
    designation: z.string().trim().min(1, "La désignation est obligatoire.").max(200, "200 caractères maximum."),
    categorie_id: z.string(),
    code_barre: z.string().trim().max(64, "64 caractères maximum."),
    etat: z.enum(["disponible", "en_reparation", "hors_service", "en_pret"]),
    date_achat: z.string(),
    valeur_achat: z
      .string()
      .trim()
      .refine((v) => v === "" || /^\d+$/.test(v.replace(/\s/g, "")), "Montant entier en FCFA (chiffres uniquement)."),
    notes: z.string(),
  });
type Valeurs = z.infer<ReturnType<typeof construireSchema>>;

interface Props {
  initial?: Materiel;
  libelleValider: string;
  onValider: (payload: MaterielPayload) => Promise<void>;
  onAnnuler?: () => void;
  /** Contenu ajouté avant les boutons (ex. sélection de photos). */
  extra?: ReactNode;
}

function versValeurs(m?: Materiel): Valeurs {
  return {
    reference: m?.reference ?? "",
    designation: m?.designation ?? "",
    categorie_id: m?.categorie_id ? String(m.categorie_id) : "",
    code_barre: m?.code_barre ?? "",
    etat: m?.etat ?? "disponible",
    date_achat: m?.date_achat ?? "",
    valeur_achat: m?.valeur_achat !== null && m?.valeur_achat !== undefined ? String(m.valeur_achat) : "",
    notes: m?.notes ?? "",
  };
}

export function MaterielForm({ initial, libelleValider, onValider, onAnnuler, extra }: Props) {
  const { data: categories } = useQuery({ queryKey: ["categories"], queryFn: categoriesApi.lister });
  // La liste arrive après l'ouverture du formulaire : la catégorie actuelle doit déjà figurer dans les choix.
  // Sinon le champ affiche « Aucune » et cette valeur est enregistrée dès qu'on passe dessus.
  const choixCategories =
    categories ?? (initial?.categorie_id ? [{ id: initial.categorie_id, nom: initial.categorie_nom ?? "…" }] : []);
  const enPret = initial?.etat === "en_pret";
  const creation = !initial;
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({ resolver: zodResolver(construireSchema(creation)), defaultValues: versValeurs(initial) });

  // Aperçu de la prochaine référence de la série de la catégorie choisie
  const categorieChoisie = useDebounce(watch("categorie_id"), 150);
  const referenceSaisie = watch("reference");
  const { data: prochaine } = useQuery({
    queryKey: ["prochaine-reference", categorieChoisie],
    queryFn: () => materielsApi.prochaineReference(categorieChoisie ? Number(categorieChoisie) : null),
    enabled: creation,
  });

  const soumettre = async (v: Valeurs) => {
    const payload: MaterielPayload = {
      reference: v.reference.trim() || (creation ? null : v.reference.trim()),
      designation: v.designation.trim(),
      categorie_id: v.categorie_id ? Number(v.categorie_id) : null,
      code_barre: v.code_barre.trim() || null,
      date_achat: v.date_achat || null,
      valeur_achat: v.valeur_achat.trim() ? Number(v.valeur_achat.replace(/\s/g, "")) : null,
      notes: v.notes.trim() || null,
    };
    if (!enPret && v.etat !== "en_pret") payload.etat = v.etat;
    await onValider(payload);
  };

  return (
    <form onSubmit={handleSubmit(soumettre)} className="space-y-4" noValidate>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ
          label="Référence"
          requis={!creation}
          erreur={errors.reference?.message}
          aide={
            creation
              ? referenceSaisie.trim()
                ? "Référence saisie manuellement."
                : `Automatique : ${prochaine?.reference ?? "…"} (série de la catégorie)`
              : undefined
          }
        >
          <input
            className={`input font-mono ${errors.reference ? "input-error" : ""}`}
            placeholder={creation ? (prochaine?.reference ?? "Générée automatiquement") : "GTV-CAM-001"}
            {...register("reference")}
          />
        </Champ>
        <Champ
          label="Code-barre"
          erreur={errors.code_barre?.message}
          aide={creation ? "Vide : code-barre EAN-13 généré automatiquement (étiquette imprimable)." : "Scannez l'étiquette avec la douchette."}
        >
          <input
            className="input font-mono"
            onKeyDown={(e) => {
              // La douchette envoie « Entrée » : on évite la soumission accidentelle
              if (e.key === "Enter") e.preventDefault();
            }}
            {...register("code_barre")}
          />
        </Champ>
        <Champ label="Désignation" requis erreur={errors.designation?.message} className="md:col-span-2">
          <input className={`input ${errors.designation ? "input-error" : ""}`} placeholder="Caméra Sony FX6" autoFocus {...register("designation")} />
        </Champ>
        <Champ label="Catégorie">
          <select className="input" {...register("categorie_id")}>
            <option value="">Aucune</option>
            {choixCategories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nom}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="État" aide={enPret ? "En prêt : l'état changera au retour." : undefined}>
          <select className="input" disabled={enPret} {...register("etat")}>
            {enPret && <option value="en_pret">{LIBELLES_ETAT.en_pret}</option>}
            {ETATS_MANUELS.map((e) => (
              <option key={e} value={e}>
                {LIBELLES_ETAT[e]}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="Date d'achat">
          <input type="date" className="input" {...register("date_achat")} />
        </Champ>
        <Champ label="Valeur d'achat (FCFA)" erreur={errors.valeur_achat?.message}>
          <input inputMode="numeric" className={`input ${errors.valeur_achat ? "input-error" : ""}`} placeholder="4500000" {...register("valeur_achat")} />
        </Champ>
        <Champ label="Notes" className="md:col-span-2">
          <textarea rows={3} className="input" {...register("notes")} />
        </Champ>
      </div>
      {extra}
      <div className="flex justify-end gap-2 pt-2">
        {onAnnuler && (
          <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
            Annuler
          </button>
        )}
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Enregistrement…" : libelleValider}
        </button>
      </div>
    </form>
  );
}
