import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Champ } from "@/components/Champ";
import { SERVICES_GTV, texteOuNull, useTypesEquipement } from "@/components/informatique/communs";
import type { Equipement, EquipementCreate } from "@/types";

const schema = z
  .object({
    type_id: z.string().min(1, "Choisissez un type."),
    identifiant: z.string().trim().max(40),
    code_barre: z.string().trim().max(64),
    marque: z.string().max(100),
    modele: z.string().max(100),
    numero_serie: z.string().max(100),
    configuration: z.string().max(4000),
    date_acquisition: z.string(),
    fournisseur: z.string().max(150),
    valeur_achat: z.string().regex(/^\d*$/, "Montant entier en FCFA."),
    fin_garantie: z.string(),
    emplacement: z.string().max(150),
    service: z.string().max(100),
    observations: z.string().max(4000),
  })
  .refine((v) => !v.date_acquisition || !v.fin_garantie || v.fin_garantie >= v.date_acquisition, {
    message: "La fin de garantie précède la date d'acquisition.",
    path: ["fin_garantie"],
  });
type Valeurs = z.infer<typeof schema>;

interface Props {
  initial?: Equipement;
  onValider: (payload: EquipementCreate) => Promise<void>;
  onAnnuler: () => void;
}

/**
 * Fiche d'un équipement du parc. À la création, l'identifiant (GTV-IT-PC-001…) et le code-barre EAN-13
 * sont attribués par le serveur quand ils sont laissés vides.
 */
export function EquipementForm({ initial, onValider, onAnnuler }: Props) {
  const { data: types } = useTypesEquipement();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: {
      type_id: initial ? String(initial.type_id) : "",
      identifiant: initial?.identifiant ?? "",
      code_barre: initial?.code_barre ?? "",
      marque: initial?.marque ?? "",
      modele: initial?.modele ?? "",
      numero_serie: initial?.numero_serie ?? "",
      configuration: initial?.configuration ?? "",
      date_acquisition: initial?.date_acquisition ?? "",
      fournisseur: initial?.fournisseur ?? "",
      valeur_achat: initial?.valeur_achat != null ? String(initial.valeur_achat) : "",
      fin_garantie: initial?.fin_garantie ?? "",
      emplacement: initial?.emplacement ?? "",
      service: initial?.service ?? "",
      observations: initial?.observations ?? "",
    },
  });

  const soumettre = async (v: Valeurs) => {
    const payload: EquipementCreate = {
      type_id: Number(v.type_id),
      identifiant: texteOuNull(v.identifiant),
      marque: texteOuNull(v.marque),
      modele: texteOuNull(v.modele),
      numero_serie: texteOuNull(v.numero_serie),
      configuration: texteOuNull(v.configuration),
      date_acquisition: v.date_acquisition || null,
      fournisseur: texteOuNull(v.fournisseur),
      valeur_achat: v.valeur_achat ? Number(v.valeur_achat) : null,
      fin_garantie: v.fin_garantie || null,
      emplacement: texteOuNull(v.emplacement),
      service: texteOuNull(v.service),
      observations: texteOuNull(v.observations),
    };
    if (!initial) payload.code_barre = texteOuNull(v.code_barre);
    await onValider(payload);
  };

  // La liste arrive après l'ouverture du formulaire : le type actuel doit déjà figurer dans les choix, sinon le
  // champ affiche « Choisir… » et perd sa valeur dès qu'on passe dessus.
  const typesProposes = types
    ? types.filter((t) => t.actif || t.id === initial?.type_id).map((t) => ({ id: t.id, libelle: `${t.nom} (${t.prefixe})` }))
    : initial
      ? [{ id: initial.type_id, libelle: initial.type_nom }]
      : [];

  return (
    <form onSubmit={handleSubmit(soumettre)} className="space-y-5" noValidate>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Champ label="Type" requis erreur={errors.type_id?.message}>
          <select autoFocus className={`input ${errors.type_id ? "input-error" : ""}`} {...register("type_id")}>
            <option value="">Choisir…</option>
            {typesProposes.map((t) => (
              <option key={t.id} value={t.id}>
                {t.libelle}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="Marque">
          <input className="input" placeholder="HP, Dell, Lenovo…" {...register("marque")} />
        </Champ>
        <Champ label="Modèle">
          <input className="input" {...register("modele")} />
        </Champ>
        <Champ label="Numéro de série">
          <input className="input font-mono" {...register("numero_serie")} />
        </Champ>
        <Champ label="Identifiant" aide={initial ? undefined : "Vide : attribué automatiquement (GTV-IT-PC-001…)."} erreur={errors.identifiant?.message}>
          <input className="input font-mono uppercase" {...register("identifiant")} />
        </Champ>
        {!initial && (
          <Champ label="Code-barre" aide="Vide : un EAN-13 interne est créé. Sinon, scannez l'étiquette existante." erreur={errors.code_barre?.message}>
            <input className="input font-mono" {...register("code_barre")} />
          </Champ>
        )}
      </div>

      <Champ label="Configuration" aide="Processeur, mémoire, disque, système… une ligne par élément.">
        <textarea rows={3} className="input" {...register("configuration")} />
      </Champ>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        <Champ label="Date d'acquisition">
          <input type="date" className="input" {...register("date_acquisition")} />
        </Champ>
        <Champ label="Fin de garantie" erreur={errors.fin_garantie?.message}>
          <input type="date" className="input" {...register("fin_garantie")} />
        </Champ>
        <Champ label="Fournisseur">
          <input className="input" {...register("fournisseur")} />
        </Champ>
        <Champ label="Valeur d'achat (FCFA)" erreur={errors.valeur_achat?.message}>
          <input inputMode="numeric" className="input" {...register("valeur_achat")} />
        </Champ>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Emplacement" aide="Bâtiment, étage, bureau…">
          <input className="input" {...register("emplacement")} />
        </Champ>
        <Champ label="Service">
          <input className="input" list="services-gtv-info" {...register("service")} />
          <datalist id="services-gtv-info">
            {SERVICES_GTV.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
        </Champ>
      </div>

      <Champ label="Observations">
        <textarea rows={2} className="input" {...register("observations")} />
      </Champ>

      <div className="flex justify-end gap-2 pt-2">
        <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
          Annuler
        </button>
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Enregistrement…" : initial ? "Enregistrer" : "Créer l'équipement"}
        </button>
      </div>
    </form>
  );
}
